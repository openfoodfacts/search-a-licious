import datetime
import json
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock, patch

import pytest
import redis.exceptions as redis_exceptions
from redis import Redis

from app._import import (
    BaseDocumentFetcher,
    gen_documents,
    gen_taxonomy_documents,
    get_document_dict,
    get_new_updates,
    get_processed_since,
    get_redis_updates,
    import_parallel,
    import_taxonomies,
    load_document_fetcher,
    perform_refresh_synonyms,
    run_items_import,
    update_alias,
)
from app._types import FetcherResult, FetcherStatus, JSONType
from app.config import Config, IndexConfig, RedisStreamConfig
from app.indexing import DocumentProcessor
from app.taxonomy import Taxonomy, TaxonomyNode
from app.updates import reset_checkpoint_after_import


class RedisXrangeClient:
    def __init__(self, xrange_return_values: list):
        self.xrange_return_values = xrange_return_values
        self.call_count = 0

    def xrange(
        self, name: str, min: str = "-", max: str = "+", count: int | None = None
    ):
        assert name == "product_updates_off"
        assert max == "+"
        assert count == 100
        if self.call_count >= len(self.xrange_return_values):
            return []
        self.call_count += 1
        return self.xrange_return_values[self.call_count - 1]


class DocumentFetcher(BaseDocumentFetcher):
    def __init__(self, config: IndexConfig, *args, **kwargs):
        self.missing_documents = kwargs.pop("missing_documents", set())
        super().__init__(config, *args, **kwargs)

    def fetch_document(self, stream_name: str, item: JSONType) -> FetcherResult:
        assert stream_name == "product_updates_off"
        id_ = item["code"]
        if id_ in self.missing_documents:
            return FetcherResult(status=FetcherStatus.REMOVED, document=None)
        return FetcherResult(
            status=FetcherStatus.FOUND,
            document={"code": id_, "name": f"Document {id_}"},
        )


class RetryThenFoundDocumentFetcher(BaseDocumentFetcher):
    """A fetcher that asks for a retry the first time it is called."""

    def __init__(self, config: IndexConfig) -> None:
        super().__init__(config)
        self.calls = 0

    def fetch_document(self, stream_name: str, item: JSONType) -> FetcherResult:
        assert stream_name == "product_updates_off"
        self.calls += 1
        if self.calls == 1:
            return FetcherResult(status=FetcherStatus.RETRY, document=None)
        return FetcherResult(
            status=FetcherStatus.FOUND,
            document={"code": item["code"], "name": f"Document {item['code']}"},
        )


class EventOnlyRemovalDocumentFetcher(BaseDocumentFetcher):
    """A fetcher handling deletions from the event only, without fetching"""

    def __init__(self, config: IndexConfig) -> None:
        super().__init__(config)
        self.calls: list[str] = []

    def fetch_document(self, stream_name: str, item: JSONType) -> FetcherResult:
        assert stream_name == "product_updates_off"
        id_ = item["code"]
        self.calls.append(id_)
        if item.get("action") == "deleted":
            return FetcherResult(
                status=FetcherStatus.REMOVED,
                document={self.config.index.id_field_name: id_},
            )
        return FetcherResult(
            status=FetcherStatus.FOUND,
            document={"code": id_, "name": f"Document {id_}"},
        )


def test_get_processed_since(default_config: IndexConfig):
    id_field_name = default_config.index.id_field_name
    return_values = [
        [
            ("1629878400000-0", {"code": "1"}),
            ("1629878400001-0", {"code": "2"}),
            ("1629878400002-0", {"code": "3"}),
            # Two updates for the same document, only the first one should be
            # returned
            ("1629878400003-0", {"code": "1"}),
            # Document 4 is missing, it should be skipped
            ("1629878400004-0", {"code": "4"}),
        ]
    ]
    redis_client = cast(Redis, RedisXrangeClient(return_values))
    # Wed Aug 25 08:00:00 2021 UTC
    start_timestamp_ms = 1629878400000  # Example start timestamp
    document_fetcher = DocumentFetcher(default_config, missing_documents={"4"})

    # Call the function and iterate over the results
    results = list(
        get_processed_since(
            redis_client,
            cast(str, default_config.redis_stream_name),
            start_timestamp_ms,
            id_field_name,
            document_fetcher,
        )
    )

    # Assertions
    assert len(results) == 4
    assert results[0] == (
        1629878400000,
        FetcherResult(
            status=FetcherStatus.FOUND, document={"code": "1", "name": "Document 1"}
        ),
    )
    assert results[1] == (
        1629878400001,
        FetcherResult(
            status=FetcherStatus.FOUND, document={"code": "2", "name": "Document 2"}
        ),
    )
    assert results[2] == (
        1629878400002,
        FetcherResult(
            status=FetcherStatus.FOUND, document={"code": "3", "name": "Document 3"}
        ),
    )
    assert results[3] == (
        1629878400004,
        FetcherResult(status=FetcherStatus.REMOVED, document=None),
    )
    results = list(
        get_processed_since(
            redis_client,
            cast(str, default_config.redis_stream_name),
            start_timestamp_ms,
            id_field_name,
            document_fetcher,
        )
    )
    # Check that results are empty
    assert not results


def test_get_processed_since_does_not_cache_retry_results(
    default_config: IndexConfig,
):
    """A RETRY result is skipped, but a later event for the same ID is fetched"""
    id_field_name = default_config.index.id_field_name
    return_values = [
        [
            ("1629878400000-0", {"code": "1"}),
            # the first fetch asked for a retry: the second event for the same
            # document must be fetched again instead of being deduplicated
            ("1629878400001-0", {"code": "1"}),
        ]
    ]
    redis_client = cast(Redis, RedisXrangeClient(return_values))
    document_fetcher = RetryThenFoundDocumentFetcher(default_config)

    results = list(
        get_processed_since(
            redis_client,
            cast(str, default_config.redis_stream_name),
            1629878400000,
            id_field_name,
            document_fetcher,
        )
    )

    assert results == [
        (
            1629878400001,
            FetcherResult(
                status=FetcherStatus.FOUND,
                document={"code": "1", "name": "Document 1"},
            ),
        )
    ]
    assert document_fetcher.calls == 2


def test_get_processed_since_replays_recreation_after_event_only_removal(
    default_config: IndexConfig,
):
    """An event-only removal must not hide a later recreation in the backlog"""
    id_field_name = default_config.index.id_field_name
    return_values = [
        [
            ("1629878400000-0", {"code": "1", "action": "deleted"}),
            # the document was recreated after its deletion
            ("1629878400001-0", {"code": "1"}),
        ]
    ]
    redis_client = cast(Redis, RedisXrangeClient(return_values))
    document_fetcher = EventOnlyRemovalDocumentFetcher(default_config)

    results = list(
        get_processed_since(
            redis_client,
            cast(str, default_config.redis_stream_name),
            1629878400000,
            id_field_name,
            document_fetcher,
        )
    )

    assert results == [
        (
            1629878400000,
            FetcherResult(
                status=FetcherStatus.REMOVED,
                document={id_field_name: "1"},
            ),
        ),
        (
            1629878400001,
            FetcherResult(
                status=FetcherStatus.FOUND,
                document={"code": "1", "name": "Document 1"},
            ),
        ),
    ]
    # the recreation was fetched instead of being skipped as already handled
    assert document_fetcher.calls == ["1", "1"]


class RedisXreadClient:
    def __init__(self, xread_return_values: list):
        self.xread_return_values = xread_return_values
        self.call_count = 0
        self.streams_history: list[dict] = []

    def xread(self, streams: dict, block: int, count: int | None = None):
        assert set(streams.keys()) == {"product_updates_off"}
        # XREAD takes plain "ms-seq" IDs, the "(" prefix is only for XRANGE
        assert all(not stream_id.startswith("(") for stream_id in streams.values())
        assert block > 0
        assert count == 100
        self.streams_history.append(dict(streams))
        if self.call_count >= len(self.xread_return_values):
            raise ValueError("No more values")
        self.call_count += 1
        return self.xread_return_values[self.call_count - 1]


def test_get_new_updates(default_config: IndexConfig):
    redis_stream_name = cast(str, default_config.redis_stream_name)
    return_values = [
        [
            (
                redis_stream_name,
                [("1629878400002-0", {"code": "4"})],
            )
        ],
        [
            (
                redis_stream_name,
                [("1629878400000-0", {"code": "1"})],
            )
        ],
        [
            (
                redis_stream_name,
                [("1629878400001-0", {"code": "2"})],
            )
        ],
        [
            (
                redis_stream_name,
                [("1629878400003-0", {"code": "3"})],
            )
        ],
    ]
    redis_client = cast(Redis, RedisXreadClient(return_values))
    document_fetcher = DocumentFetcher(default_config, missing_documents={"4"})

    # Call the function and iterate over the results
    updates_iter = get_new_updates(
        redis_client,
        [redis_stream_name],
        {redis_stream_name: default_config.index.id_field_name},
        {redis_stream_name: document_fetcher},
    )

    result = next(updates_iter)
    assert result == (
        redis_stream_name,
        1629878400002,
        "1629878400002-0",
        FetcherResult(status=FetcherStatus.REMOVED, document=None),
    )

    result = next(updates_iter)
    assert result == (
        redis_stream_name,
        1629878400000,
        "1629878400000-0",
        FetcherResult(
            status=FetcherStatus.FOUND, document={"code": "1", "name": "Document 1"}
        ),
    )

    result = next(updates_iter)
    assert result == (
        redis_stream_name,
        1629878400001,
        "1629878400001-0",
        FetcherResult(
            status=FetcherStatus.FOUND, document={"code": "2", "name": "Document 2"}
        ),
    )

    result = next(updates_iter)
    assert result == (
        redis_stream_name,
        1629878400003,
        "1629878400003-0",
        FetcherResult(
            status=FetcherStatus.FOUND, document={"code": "3", "name": "Document 3"}
        ),
    )
    # we started from "$" (no position given) as there is no checkpoint, then
    # used the plain ID of the last read entry as the cursor (XREAD is
    # exclusive, unlike XRANGE)
    assert redis_client.streams_history == [  # type: ignore
        {redis_stream_name: "$"},
        {redis_stream_name: "1629878400002-0"},
        {redis_stream_name: "1629878400000-0"},
        {redis_stream_name: "1629878400001-0"},
    ]


def test_get_new_updates_yields_retry_and_does_not_cache_it(
    default_config: IndexConfig,
):
    """RETRY results reach the daemon, and the ID is not marked as fetched"""
    redis_stream_name = cast(str, default_config.redis_stream_name)
    return_values = [
        [(redis_stream_name, [("1629878400000-0", {"code": "1"})])],
        [(redis_stream_name, [("1629878400001-0", {"code": "1"})])],
    ]
    redis_client = cast(Redis, RedisXreadClient(return_values))
    document_fetcher = RetryThenFoundDocumentFetcher(default_config)

    updates_iter = get_new_updates(
        redis_client,
        [redis_stream_name],
        {redis_stream_name: default_config.index.id_field_name},
        {redis_stream_name: document_fetcher},
    )

    assert next(updates_iter) == (
        redis_stream_name,
        1629878400000,
        "1629878400000-0",
        FetcherResult(status=FetcherStatus.RETRY, document=None),
    )
    # the RETRY result was not cached: the next event for the same document is
    # fetched and yielded
    assert next(updates_iter) == (
        redis_stream_name,
        1629878400001,
        "1629878400001-0",
        FetcherResult(
            status=FetcherStatus.FOUND,
            document={"code": "1", "name": "Document 1"},
        ),
    )
    assert document_fetcher.calls == 2


def test_get_new_updates_starts_from_given_position(default_config: IndexConfig):
    """The generator must start from the given position, not from `$`"""
    redis_stream_name = cast(str, default_config.redis_stream_name)
    return_values = [
        [(redis_stream_name, [("1629878400005-0", {"code": "5"})])],
    ]
    redis_client = cast(Redis, RedisXreadClient(return_values))
    document_fetcher = DocumentFetcher(default_config)

    updates_iter = get_new_updates(
        redis_client,
        [redis_stream_name],
        {redis_stream_name: default_config.index.id_field_name},
        {redis_stream_name: document_fetcher},
        min_ids={redis_stream_name: "1629878400004-0"},
    )
    result = next(updates_iter)
    assert result[2] == "1629878400005-0"
    assert redis_client.streams_history[0] == {  # type: ignore
        redis_stream_name: "1629878400004-0"
    }


def test_get_new_updates_stops_when_stop_event_is_set(default_config: IndexConfig):
    """The generator must end when the stop event is set"""
    redis_stream_name = cast(str, default_config.redis_stream_name)
    redis_client = cast(Redis, RedisXreadClient([]))
    document_fetcher = DocumentFetcher(default_config)
    stop_event = threading.Event()

    updates_iter = get_new_updates(
        redis_client,
        [redis_stream_name],
        {redis_stream_name: default_config.index.id_field_name},
        {redis_stream_name: document_fetcher},
        stop_event=stop_event,
    )
    stop_event.set()
    assert list(updates_iter) == []
    # xread was never called: the stop was noticed before reading
    assert redis_client.streams_history == []  # type: ignore


def test_load_document_fetcher(default_config):
    fetcher = load_document_fetcher(default_config)
    assert isinstance(fetcher, BaseDocumentFetcher)


def test_get_document_dict(default_config):
    class MockDocumentProcessor:
        def from_result(self, row):
            doc = row.document
            if doc["_id"] == "id1":
                return FetcherResult(
                    status=FetcherStatus.FOUND,
                    document={
                        "field1_processed": doc["field1"],
                        "field2_processed": doc["field2"],
                        "_id": doc["_id"],
                    },
                )
            elif doc["_id"] == "id2":
                return FetcherResult(
                    status=FetcherStatus.REMOVED, document={"_id": doc["_id"]}
                )
            elif doc["_id"] == "id3":
                return FetcherResult(
                    status=FetcherStatus.SKIP, document={"_id": doc["_id"]}
                )
            else:
                return FetcherResult(status=FetcherStatus.FOUND, document=None)

    processor = MockDocumentProcessor()
    next_index = "index1"
    row_1 = FetcherResult(
        status=FetcherStatus.FOUND,
        document={"field1": "value1", "field2": "value2", "_id": "id1"},
    )
    # will be removed
    row_2 = FetcherResult(
        status=FetcherStatus.FOUND,
        document={"field1": "value1", "field2": "value2", "_id": "id2"},
    )
    # will be skipped
    row_3 = FetcherResult(
        status=FetcherStatus.FOUND,
        document={"field1": "value1", "field2": "value2", "_id": "id3"},
    )
    # will be skipped too
    row_4 = FetcherResult(
        status=FetcherStatus.FOUND,
        document={"field1": "value1", "field2": "value2", "_id": "id4"},
    )

    action = get_document_dict(processor, row_1, next_index)
    assert action == {
        "_source": {"field1_processed": "value1", "field2_processed": "value2"},
        "_index": "index1",
        "_id": "id1",
    }
    action = get_document_dict(processor, row_2, next_index)
    assert action == {
        "_op_type": "delete",
        "_index": "index1",
        "_id": "id2",
    }

    action = get_document_dict(processor, row_3, next_index)
    assert action is None

    action = get_document_dict(processor, row_4, next_index)
    assert action is None


def test_gen_documents(default_config):
    processor = DocumentProcessor(default_config)
    tmp_path = Path(tempfile.mkdtemp()) / "input.jsonl"

    items = [
        {"categories_tags": ["en:beverages"], "code": f"{i:03}"} for i in range(150)
    ]
    # Make the first item invalid
    items[0].pop("code")
    tmp_path.write_text("\n".join(json.dumps(item) for item in items))
    next_index = "index1"
    start_datetime = datetime.datetime.now(datetime.UTC)
    num_items = 100
    num_processes = 4
    process_id = 0

    documents = list(
        gen_documents(
            processor,
            tmp_path,
            next_index,
            num_items,
            num_processes,
            process_id,
        )
    )
    tmp_path.unlink()
    tmp_path.parent.rmdir()

    assert len(documents) == 24  # (100 / 4) - 1 = 24

    ids = [f"{i:03}" for i in range(num_items) if i % num_processes == 0]
    ids.pop(0)  # Remove the first item which is invalid
    for i in range(len(documents)):
        document = documents[i]
        assert (
            document["_index"] == next_index
        )  # All documents should have the same index
        assert "last_indexed_datetime" in document["_source"]
        last_indexed_datetime = document["_source"].pop("last_indexed_datetime")
        assert isinstance(last_indexed_datetime, str)
        assert datetime.datetime.fromisoformat(last_indexed_datetime) > start_datetime
        assert "categories" in document["_source"]
        assert document["_source"] == {
            "obsolete": False,
            "categories": ["en:beverages"],
            "code": ids[i],
        }


def test_update_alias(default_config):
    es_mock = MagicMock()
    next_index = "index1"
    index_alias = "alias1"

    update_alias(es_mock, next_index, index_alias)

    es_mock.indices.update_aliases.assert_called_once_with(
        actions=[
            {
                "remove": {
                    "alias": index_alias,
                    "index": f"{index_alias}-*",
                },
            },
            {"add": {"alias": index_alias, "index": next_index}},
        ]
    )


def test_get_redis_updates_ignores_removal_of_absent_document(
    default_global_config: Config,
):
    off_config: IndexConfig = default_global_config.indices["off"]
    results = [
        # the document was created then deleted after the dump
        (False, {"delete": {"_id": "4", "status": 404}}),
        (False, {"index": {"_id": "5", "status": 400}}),
    ]
    with (
        patch("app._import.Index"),
        patch("app._import.load_document_fetcher"),
        patch("app._import.get_redis_products", MagicMock(return_value=iter([]))),
        patch(
            "app._import.get_last_indexed_timestamp_ms",
            MagicMock(return_value=1629878400000),
        ),
        patch("app._import.parallel_bulk", MagicMock(return_value=results)) as bulk,
    ):
        num_errors = get_redis_updates(MagicMock(), "off-index", off_config)

    # parallel_bulk must not raise on a 404 delete
    assert bulk.call_args.kwargs["ignore_status"] == 404
    # only the real failure is counted
    assert num_errors == 1


def test_perform_refresh_synonyms_uses_elasticsearch_index_name(
    default_config: IndexConfig,
):
    """Search analyzers are reloaded on the index (alias) name, not on the config id"""
    assert default_config.index.name != "off"
    with (
        patch("app._import.refresh_synonyms") as refresh,
        patch("app._import.check_synonyms_sets_size"),
    ):
        perform_refresh_synonyms("off", default_config)
    refresh.assert_called_once_with(default_config.index.name, default_config)


def _patch_last_modified_search(hits: list[dict]):
    """Make the search of the most recently modified document return `hits`"""
    results = [MagicMock(to_dict=MagicMock(return_value=hit)) for hit in hits]
    search = MagicMock()
    search.return_value.filter.return_value.sort.return_value.extra.return_value.execute.return_value = (
        results
    )
    return search


def test_get_redis_updates_catches_up_from_last_modified(default_config: IndexConfig):
    last_modified = default_config.index.last_modified_field_name
    products = MagicMock(return_value=iter([]))
    with (
        patch("app._import.Index"),
        patch(
            "app.checkpoints.Search",
            _patch_last_modified_search([{last_modified: 12.5}]),
        ),
        patch("app._import.get_redis_products", products),
        patch("app._import.parallel_bulk", return_value=[]) as bulk,
    ):
        assert get_redis_updates(MagicMock(), "idx", default_config) == 0
    bulk.assert_called_once()
    # timestamp in milliseconds
    assert products.call_args.args[5] == 12500


def test_get_redis_updates_fails_on_empty_index(default_config: IndexConfig):
    """An empty index has no date to catch up from: skipping would lose updates"""
    with (
        patch("app._import.Index"),
        patch("app.checkpoints.Search", _patch_last_modified_search([])),
        patch("app._import.get_redis_products") as products,
        patch("app._import.parallel_bulk") as bulk,
        pytest.raises(RuntimeError, match="--skip-updates"),
    ):
        get_redis_updates(MagicMock(), "idx", default_config)
    products.assert_not_called()
    bulk.assert_not_called()


def test_get_redis_updates_fails_without_last_modified(default_config: IndexConfig):
    with (
        patch("app._import.Index"),
        patch("app.checkpoints.Search", _patch_last_modified_search([{"code": "1"}])),
        patch("app._import.get_redis_products") as products,
        patch("app._import.parallel_bulk") as bulk,
        pytest.raises(RuntimeError, match="--skip-updates"),
    ):
        get_redis_updates(MagicMock(), "idx", default_config)
    products.assert_not_called()
    bulk.assert_not_called()


def test_gen_taxonomy_documents_synonyms_without_name(default_config: IndexConfig):
    """A language may have synonyms but no name for an entry"""
    taxonomy = Taxonomy("categories")
    taxonomy.nodes["en:milk"] = TaxonomyNode(
        id="en:milk",
        names={"en": "Milk"},
        # no name in French, but synonyms
        synonyms={"en": ["Cow milk"], "fr": ["lait de vache", "lait"]},
    )
    default_config.taxonomy.preprocessor = None
    with patch("app._import.iter_taxonomies", return_value=[taxonomy]):
        documents = list(
            gen_taxonomy_documents(default_config, "next-index", {"en", "fr"})
        )

    assert len(documents) == 1
    source = documents[0]["_source"]
    assert source["name"] == {"en": "Milk"}
    # without a name, synonyms are only sorted by length
    assert source["synonyms"]["fr"]["input"] == ["lait", "lait de vache"]
    # the name comes first when there is one
    assert source["synonyms"]["en"]["input"][0] == "Milk"


@contextmanager
def _mock_full_import():
    """Mock everything of a full import but the catch-up and the alias update"""
    pool = MagicMock()
    pool.return_value.__enter__.return_value = pool.return_value
    with (
        patch("app._import.connection"),
        patch("app._import.generate_index_object"),
        patch("app._import.wait_index_health"),
        patch("app._import.Pool", pool),
        patch("app._import.import_parallel", return_value=(0, 0, [])),
        patch("app._import.update_alias") as update_alias_mock,
    ):
        yield update_alias_mock


def test_run_items_import_does_not_publish_empty_index_without_catch_up(
    default_config: IndexConfig,
):
    """An empty import must not replace the live index while skipping updates"""
    with (
        _mock_full_import() as update_alias_mock,
        patch("app._import.Index"),
        patch("app.checkpoints.Search", _patch_last_modified_search([])),
        pytest.raises(RuntimeError),
    ):
        run_items_import(Path("items.jsonl"), 1, default_config)
    update_alias_mock.assert_not_called()


def test_run_items_import_skip_updates_still_publishes(default_config: IndexConfig):
    with _mock_full_import() as update_alias_mock:
        run_items_import(Path("items.jsonl"), 1, default_config, skip_updates=True)
    update_alias_mock.assert_called_once()


def test_reset_checkpoint_after_import(default_config: IndexConfig):
    """The import moves the daemon checkpoint to the most recent document"""
    redis_client_mock = MagicMock()
    es_client_mock = MagicMock()
    with (
        patch(
            "app.updates.connection.get_redis_client",
            MagicMock(return_value=redis_client_mock),
        ),
        patch(
            "app.updates.get_last_indexed_timestamp_ms",
            MagicMock(return_value=1629878400123),
        ),
    ):
        reset_checkpoint_after_import(es_client_mock, default_config)

    redis_client_mock.set.assert_called_once_with(
        "searchalicious:checkpoint:product_updates_off:openfoodfacts", "1629878400123-0"
    )


def test_reset_checkpoint_after_import_with_empty_index(default_config: IndexConfig):
    """An empty index leaves the checkpoint untouched"""
    redis_client_mock = MagicMock()
    with (
        patch(
            "app.updates.connection.get_redis_client",
            MagicMock(return_value=redis_client_mock),
        ),
        patch(
            "app.updates.get_last_indexed_timestamp_ms", MagicMock(return_value=None)
        ),
    ):
        reset_checkpoint_after_import(MagicMock(), default_config)

    redis_client_mock.set.assert_not_called()


def test_reset_checkpoint_after_import_redis_failure(default_config: IndexConfig):
    """A Redis failure does not fail the import"""
    redis_client_mock = MagicMock()
    redis_client_mock.set.side_effect = redis_exceptions.ConnectionError("boom")
    with (
        patch(
            "app.updates.connection.get_redis_client",
            MagicMock(return_value=redis_client_mock),
        ),
        patch(
            "app.updates.get_last_indexed_timestamp_ms",
            MagicMock(return_value=1629878400123),
        ),
    ):
        # must not raise
        reset_checkpoint_after_import(MagicMock(), default_config)


@pytest.mark.parametrize("success", [0, 5])
def test_import_taxonomies_logs_errors(default_config: IndexConfig, success, caplog):
    """Errors are logged when some, not only when all, documents failed"""
    errors = [{"index": {"_id": "en:x", "status": 400, "error": "mapping"}}]
    with (
        patch("app._import.connection.current_es_client"),
        patch("app._import.gen_taxonomy_documents", return_value=iter([])),
        patch("app._import.bulk", return_value=(success, errors)),
        caplog.at_level("ERROR"),
    ):
        import_taxonomies(default_config, "next-index")
    assert "Encountered 1 errors while importing taxonomies" in caplog.text


def test_import_taxonomies_no_error_no_log(default_config: IndexConfig, caplog):
    with (
        patch("app._import.connection.current_es_client"),
        patch("app._import.gen_taxonomy_documents", return_value=iter([])),
        patch("app._import.bulk", return_value=(5, [])),
        caplog.at_level("ERROR"),
    ):
        import_taxonomies(default_config, "next-index")
    assert caplog.text == ""


def _write_items(tmp_path: Path, codes: list[str]) -> Path:
    path = tmp_path / "items.jsonl"
    path.write_text(
        "\n".join(
            json.dumps({"code": code, "categories_tags": ["en:beverages"]})
            for code in codes
        )
    )
    return path


def _fail_for_code_002(real_get_document_dict):
    """get_document_dict failing (like a preprocessor would) for one code"""

    def get_document_dict_or_fail(processor, result, index_name):
        if result.document and result.document["code"] == "002":
            raise ValueError("boom")
        return real_get_document_dict(processor, result, index_name)

    return get_document_dict_or_fail


def _bulk_consuming_actions(es, actions, **kwargs):
    """A bulk() that reads its actions, like the real one"""
    return len(list(actions)), []


def test_gen_documents_describes_documents_that_fail(
    default_config: IndexConfig, tmp_path: Path
):
    path = _write_items(tmp_path, ["001", "002", "003"])
    errors: list = []
    with patch("app._import.get_document_dict", _fail_for_code_002(get_document_dict)):
        documents = list(
            gen_documents(
                DocumentProcessor(default_config), path, "index1", None, 1, 0, errors
            )
        )
    assert [d["_id"] for d in documents] == ["001", "003"]
    assert errors == [{"id": "002", "error": "ValueError: boom"}]


def test_gen_documents_describes_row_that_is_not_an_object(
    default_config: IndexConfig, tmp_path: Path
):
    """A failing row without an id is described with `id: None`"""
    path = tmp_path / "items.jsonl"
    path.write_text("[1, 2]")
    errors: list = []
    documents = list(
        gen_documents(
            DocumentProcessor(default_config), path, "index1", None, 1, 0, errors
        )
    )
    assert documents == []
    assert len(errors) == 1
    assert errors[0]["id"] is None
    assert errors[0]["error"]


def test_import_parallel_reports_documents_that_fail(
    default_config: IndexConfig, tmp_path: Path
):
    path = _write_items(tmp_path, ["001", "002", "003"])
    with (
        patch("app._import.connection"),
        patch("app._import.bulk", _bulk_consuming_actions),
        patch("app._import.get_document_dict", _fail_for_code_002(get_document_dict)),
    ):
        process_num, success, errors = import_parallel(
            default_config, path, "index1", None, 1, 0
        )
    assert (process_num, success) == (0, 2)
    assert errors == [
        {"document_preparation_error": {"id": "002", "error": "ValueError: boom"}}
    ]


def test_import_parallel_keeps_indexing_errors(
    default_config: IndexConfig, tmp_path: Path
):
    """Indexing and preparation errors are reported together"""
    path = _write_items(tmp_path, ["001", "002"])
    indexing_error = {"index": {"_id": "001", "status": 400, "error": "mapping"}}

    def bulk(es, actions, **kwargs):
        return len(list(actions)), [indexing_error]

    with (
        patch("app._import.connection"),
        patch("app._import.bulk", bulk),
        patch("app._import.get_document_dict", _fail_for_code_002(get_document_dict)),
    ):
        _, _, errors = import_parallel(default_config, path, "index1", None, 1, 0)
    assert len(errors) == 2
    assert errors[0] == indexing_error
    assert "document_preparation_error" in errors[1]


def test_run_items_import_counts_documents_that_fail(
    default_config: IndexConfig, tmp_path: Path, caplog
):
    """The import error count (hence the exit code) includes skipped documents"""
    path = _write_items(tmp_path, ["001", "002", "003"])
    pool = MagicMock()
    pool.return_value.__enter__.return_value = pool.return_value
    with (
        patch("app._import.connection"),
        patch("app._import.generate_index_object"),
        patch("app._import.wait_index_health"),
        patch("app._import.Pool", pool),
        patch("app._import.bulk", _bulk_consuming_actions),
        patch("app._import.get_document_dict", _fail_for_code_002(get_document_dict)),
        patch("app._import.update_alias"),
        caplog.at_level("ERROR"),
    ):
        num_errors = run_items_import(path, 1, default_config, skip_updates=True)
    assert num_errors == 1
    assert "document_preparation_error" in caplog.text
    assert "'id': '002'" in caplog.text


def test_get_new_updates_keeps_a_cursor_per_stream(default_config):
    redis_client = MagicMock()
    redis_client.xread.side_effect = [
        [
            ("stream_a", [("1629878400001-0", {"code": "1"})]),
            ("stream_b", [("1629878400002-0", {"code": "2"})]),
        ],
        [("stream_b", [("1629878400003-0", {"code": "3"})])],
        [],
    ]
    cursors: list[dict[str, str]] = []

    def restart_requested() -> bool:
        cursors.append(dict(redis_client.xread.call_args.kwargs["streams"]))
        # ask to stop reading after the third read
        return len(cursors) == 3

    fetcher = MagicMock()
    fetcher.fetch_document.return_value = FetcherResult(
        status=FetcherStatus.FOUND, document={"code": "1"}
    )
    updates = list(
        get_new_updates(
            redis_client,
            ["stream_a", "stream_b"],
            id_field_names={"stream_a": "code", "stream_b": "code"},
            document_fetchers={"stream_a": fetcher, "stream_b": fetcher},
            min_ids={"stream_a": "1629878400000-0", "stream_b": "1629878400000-0"},
            restart_requested=restart_requested,
        )
    )

    assert [(stream, stream_id) for stream, _, stream_id, _ in updates] == [
        ("stream_a", "1629878400001-0"),
        ("stream_b", "1629878400002-0"),
        ("stream_b", "1629878400003-0"),
    ]
    assert cursors == [
        # the cursors after the events of each read were consumed
        {"stream_a": "1629878400001-0", "stream_b": "1629878400002-0"},
        {"stream_a": "1629878400001-0", "stream_b": "1629878400003-0"},
        {"stream_a": "1629878400001-0", "stream_b": "1629878400003-0"},
    ]
    assert redis_client.xread.call_count == 3


class FakeStreams:
    """The XREAD of Redis: every stream with events after its cursor answers"""

    def __init__(self, stop_event: threading.Event, **events: list[int]):
        self.stop_event = stop_event
        self.events = events

    def xread(self, streams, block, count):
        response = []
        for name, cursor in streams.items():
            after = int(cursor.split("-")[0])
            batch = [
                (f"{i}-0", {"code": f"{name}-{i}"})
                for i in self.events[name]
                if i > after
            ][:count]
            if batch:
                response.append((name, batch))
        if not response:
            self.stop_event.set()
        return response


def _read_by_priority(
    priorities: dict[str, int], batch_size: int = 2, **events: list[int]
):
    """Return (redis, reader, entries reported as read) for these streams"""
    stop_event = threading.Event()
    redis_client = FakeStreams(stop_event, **events)
    fetcher = MagicMock()
    fetcher.fetch_document.return_value = FetcherResult(
        status=FetcherStatus.FOUND, document={}
    )
    read: list[str] = []
    reader = get_new_updates(
        cast(Redis, redis_client),
        list(events),
        id_field_names={name: "code" for name in events},
        document_fetchers={name: fetcher for name in events},
        min_ids={name: "0-0" for name in events},
        batch_size=batch_size,
        stop_event=stop_event,
        on_batch_read=lambda name, batch: read.extend([name] * len(batch)),
        priorities=priorities,
    )
    return redis_client, reader, read


def _names_and_ids(updates):
    return [(name, stream_id) for name, _, stream_id, _ in updates]


def test_get_new_updates_reads_lower_priority_once_the_higher_one_is_empty():
    _, reader, read = _read_by_priority(
        {"main": 0, "bulk": 1}, bulk=[1, 2], main=[3, 4, 5]
    )

    assert _names_and_ids(reader) == [
        ("main", "3-0"),
        ("main", "4-0"),
        ("main", "5-0"),
        # left aside while "main" had events, and not lost
        ("bulk", "1-0"),
        ("bulk", "2-0"),
    ]
    # the events left aside are not counted as read
    assert read == ["main"] * 3 + ["bulk"] * 2


def test_get_new_updates_goes_back_to_higher_priority_after_one_batch():
    redis_client, reader, _ = _read_by_priority(
        {"main": 0, "bulk": 1}, bulk=[1, 2, 3, 4, 5], main=[]
    )
    first = [next(reader)]
    # an update arrives while the bulk backlog is being processed
    redis_client.events["main"].append(10)

    assert _names_and_ids(first + list(reader)) == [
        ("bulk", "1-0"),
        # the batch in progress is finished first
        ("bulk", "2-0"),
        ("main", "10-0"),
        ("bulk", "3-0"),
        ("bulk", "4-0"),
        ("bulk", "5-0"),
    ]


@pytest.mark.parametrize("priorities", [{}, {"first": 1, "second": 1}])
def test_get_new_updates_reads_streams_of_same_priority_together(priorities):
    _, reader, _ = _read_by_priority(priorities, first=[1, 2, 3], second=[4])

    assert _names_and_ids(reader) == [
        ("first", "1-0"),
        ("first", "2-0"),
        ("second", "4-0"),
        ("first", "3-0"),
    ]


def _with_bulk_stream(config: IndexConfig) -> IndexConfig:
    return config.model_copy(
        update={"redis_streams": [RedisStreamConfig(name="bulk", priority=1)]}
    )


def test_get_redis_updates_catches_up_every_stream(default_config: IndexConfig):
    """The updates of all the streams are applied to the new index"""
    with (
        patch("app._import.Index"),
        patch("app._import.load_document_fetcher"),
        patch(
            "app._import.get_redis_products", MagicMock(return_value=iter([]))
        ) as products,
        patch(
            "app._import.get_last_indexed_timestamp_ms",
            MagicMock(return_value=1629878400000),
        ),
        # consume the documents, as the real helper does
        patch(
            "app._import.parallel_bulk",
            MagicMock(side_effect=lambda _, docs, **kwargs: list(docs)),
        ),
    ):
        get_redis_updates(MagicMock(), "idx", _with_bulk_stream(default_config))

    assert [c.args[0] for c in products.call_args_list] == [
        "product_updates_off",
        "bulk",
    ]


def test_reset_checkpoint_after_import_of_every_stream(default_config: IndexConfig):
    redis_client_mock = MagicMock()
    with (
        patch(
            "app.updates.connection.get_redis_client",
            MagicMock(return_value=redis_client_mock),
        ),
        patch(
            "app.updates.get_last_indexed_timestamp_ms",
            MagicMock(return_value=1629878400123),
        ),
    ):
        reset_checkpoint_after_import(MagicMock(), _with_bulk_stream(default_config))

    assert [c.args for c in redis_client_mock.set.call_args_list] == [
        (
            "searchalicious:checkpoint:product_updates_off:openfoodfacts",
            "1629878400123-0",
        ),
        ("searchalicious:checkpoint:bulk:openfoodfacts", "1629878400123-0"),
    ]
