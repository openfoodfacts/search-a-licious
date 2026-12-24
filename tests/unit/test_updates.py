"""Tests of the update daemon (app.updates)."""

import _thread
import threading
from typing import cast
from unittest.mock import MagicMock, patch

import elasticsearch
import pytest
import redis.exceptions as redis_exceptions
from elasticsearch import NotFoundError

from app._import import BaseDocumentFetcher
from app._types import FetcherResult, FetcherStatus
from app.config import Config, IndexConfig, RedisStreamConfig
from app.exceptions import TransientFetcherError
from app.updates import (
    UpdatesStateRecorder,
    WaitingStreams,
    index_result_and_track_event,
    is_retryable_error,
    retry_delay,
    run_update_daemon,
    wait_for_start_positions,
)

# A daemon that consumes a finite list of updates stops itself (see
# StopWhenExhausted). If a test does not provide the events the daemon needs,
# it would loop forever: this watchdog fails the test after a fixed delay
# instead of blocking the whole test run.
DAEMON_TEST_TIMEOUT = 20.0


class DaemonTimeout(AssertionError):
    """Raised in the test thread when the daemon does not finish in time"""


def run_with_timeout(func, *args, **kwargs):
    """Call func, failing the test if it does not return in time

    The watchdog interrupts the test thread (which is blocked in the daemon),
    and the resulting KeyboardInterrupt is turned into an AssertionError so
    that the test is reported as a failure, not an error.
    """
    timed_out = threading.Event()

    def _on_timeout():
        timed_out.set()
        _thread.interrupt_main()

    watchdog = threading.Timer(DAEMON_TEST_TIMEOUT, _on_timeout)
    watchdog.daemon = True
    watchdog.start()
    try:
        return func(*args, **kwargs)
    except KeyboardInterrupt:
        if not timed_out.is_set():
            raise
        raise DaemonTimeout(
            f"update daemon still running after {DAEMON_TEST_TIMEOUT:.0f}s"
        ) from None
    finally:
        watchdog.cancel()


def api_meta_response(status: int):
    """Build the response metadata needed to construct an ApiError"""
    import elastic_transport

    return elastic_transport.ApiResponseMeta(
        status=status,
        http_version="1.1",
        headers=elastic_transport.HttpHeaders(),
        duration=0.0,
        node=None,  # type: ignore[arg-type]
    )


class DocumentFetcher(BaseDocumentFetcher):
    """Document fetcher returning a ready-made document, without any network"""

    def __init__(self, config: IndexConfig, *args, **kwargs):
        super().__init__(config)

    def fetch_document(self, stream_name: str, item: dict) -> FetcherResult:
        return cast(FetcherResult, item)


def make_daemon_mocks(off_config: IndexConfig, updates: list):
    """Return (connection_mock, es_client_mock, redis_client_mock) for the daemon.

    The checkpoint is pre-populated so that the daemon does not try to derive
    its start position from the index (that's tested separately).
    """
    es_client_mock = MagicMock()
    redis_client_mock = MagicMock()
    # a checkpoint exists: the daemon resumes from it
    redis_client_mock.get.return_value = "1629878399999-0"
    redis_client_mock.ping.return_value = True
    connection_mock = MagicMock()
    connection_mock.get_es_client.return_value = es_client_mock
    connection_mock.get_redis_client.return_value = redis_client_mock
    return connection_mock, es_client_mock, redis_client_mock


class StopWhenExhausted:
    """Wrap updates so that the daemon stops once they are all processed.

    The real generator blocks until new events arrive; a finite test list does
    not, so the daemon would loop forever. Setting the stop event mimics the
    daemon being stopped after the last event.
    """

    def __init__(self, updates: list, reader=None):
        self.updates = updates
        self.stop_event: threading.Event | None = None
        self.reader = reader

    def __iter__(self):
        yield from (self.reader() if self.reader is not None else iter(self.updates))
        assert self.stop_event is not None
        self.stop_event.set()


def _patch_last_modified_search(hits: list[dict]):
    """Make the search of the most recently modified document return `hits`"""
    results = [MagicMock(to_dict=MagicMock(return_value=hit)) for hit in hits]
    search = MagicMock()
    search.return_value.sort.return_value.extra.return_value.execute.return_value = (
        results
    )
    return search


STOP_EVENTS: list[threading.Event] = []


def _install_stop_after_first_read(stop_event):
    """Fake _install_signal_handlers that stops the daemon after one read

    The real generator blocks until new events arrive, while the mocked one
    returns immediately: without this the daemon would spin forever.
    """
    STOP_EVENTS.append(stop_event)


def empty_updates_then_stop(*args, **kwargs):
    """Empty generator mock that stops the daemon once it was read"""
    assert STOP_EVENTS
    STOP_EVENTS[-1].set()
    return iter([])


def with_batch_count(updates: list, pending_ref: list[int] | None = None):
    """Yield updates while a shared counter mimics the events read in advance.

    The real generator reads a whole batch from Redis before yielding its
    entries, so the events of the batch that were not yielded yet are "in
    memory". This fake reader reproduces that: `pending_ref` is incremented
    for each event before the first one is yielded.
    """

    def _reader():
        if pending_ref is not None:
            pending_ref[0] += len(updates)
        for update in updates:
            if pending_ref is not None:
                pending_ref[0] -= 1
            yield update

    return _reader


def run_daemon_for_test(
    global_config: Config,
    off_config: IndexConfig,
    updates: list,
    connection_mock: MagicMock | None = None,
    pending_ref: list[int] | None = None,
):
    """Run the daemon on a fixed list of updates, patching the exit paths."""
    if connection_mock is None:
        connection_mock, _, _ = make_daemon_mocks(off_config, updates)
    updates_wrapper = StopWhenExhausted(
        updates, reader=with_batch_count(updates, pending_ref)
    )
    stop_events: list[threading.Event] = []

    def _install(stop_event):
        stop_events.append(stop_event)
        updates_wrapper.stop_event = stop_event

    with (
        patch("app.updates.connection", connection_mock),
        patch(
            "app.updates.load_document_fetcher",
            MagicMock(return_value=DocumentFetcher(off_config)),
        ),
        patch(
            "app.updates.get_new_updates",
            MagicMock(side_effect=lambda *args, **kwargs: iter(updates_wrapper)),
        ),
        # the signal handlers can't be installed outside the main thread
        patch("app.updates._install_signal_handlers", _install),
    ):
        run_with_timeout(run_update_daemon, global_config)
    return connection_mock


def test_run_update_daemon_ignores_removal_of_absent_document(
    default_global_config: Config,
):
    off_config: IndexConfig = default_global_config.indices["off"]
    es_client_mock = MagicMock()
    # result not_found is important it means it's a document 404, not a missing index
    es_client_mock.delete.side_effect = NotFoundError(
        "not found", api_meta_response(404), {"_id": "1", "result": "not_found"}
    )
    connection_mock, _, redis_client_mock = make_daemon_mocks(off_config, [])
    connection_mock.get_es_client.return_value = es_client_mock
    updates = [
        (
            "product_updates_off",
            1629878400000,
            "1629878400000-0",
            FetcherResult(status=FetcherStatus.REMOVED, document={"code": "4"}),
        ),
        (
            "product_updates_off",
            1629878400001,
            "1629878400001-0",
            FetcherResult(
                status=FetcherStatus.FOUND, document={"code": "5", "name": "Doc 5"}
            ),
        ),
    ]
    run_daemon_for_test(
        default_global_config, off_config, updates, connection_mock=connection_mock
    )

    es_client_mock.delete.assert_called_once()
    # the daemon went on with the next update
    es_client_mock.index.assert_called_once()
    # the checkpoint was moved after each event
    set_calls = [c.args for c in redis_client_mock.set.mock_calls]
    assert set_calls == [
        (
            "searchalicious:checkpoint:product_updates_off:openfoodfacts",
            "1629878400000-0",
        ),
        (
            "searchalicious:checkpoint:product_updates_off:openfoodfacts",
            "1629878400001-0",
        ),
    ]


def test_run_update_daemon(default_global_config: Config):
    off_config: IndexConfig = default_global_config.indices["off"]
    document_fetcher_mock = DocumentFetcher(off_config)

    updates = [
        (
            "product_updates_off",
            1629878400000,
            "1629878400000-0",
            FetcherResult(
                status=FetcherStatus.FOUND, document={"code": "1", "name": "Document 1"}
            ),
        ),
        (
            "product_updates_off",
            1629878400001,
            "1629878400001-0",
            FetcherResult(
                status=FetcherStatus.FOUND, document={"code": "2", "name": "Document 2"}
            ),
        ),
        (
            "product_updates_off",
            1629878400002,
            "1629878400002-0",
            FetcherResult(
                status=FetcherStatus.FOUND, document={"code": "3", "name": "Document 3"}
            ),
        ),
        (
            "product_updates_off",
            1629878400003,
            "1629878400003-0",
            FetcherResult(
                status=FetcherStatus.REMOVED,
                document={"code": "4", "name": "Document 4"},
            ),
        ),
        (
            "product_updates_off",
            1629878400004,
            "1629878400004-0",
            FetcherResult(status=FetcherStatus.FOUND, document=None),
        ),
        # to skip
        (
            "product_updates_off",
            1629878400005,
            "1629878400005-0",
            FetcherResult(
                status=FetcherStatus.SKIP, document={"code": "6", "name": "Document 6"}
            ),
        ),
        # this corresponds to id in document_denylist
        (
            "product_updates_off",
            1629878400006,
            "1629878400006-0",
            FetcherResult(
                status=FetcherStatus.FOUND,
                document={"code": "8901552007122", "name": "Denyed Document"},
            ),
        ),
    ]

    connection_mock, _, redis_client_mock = make_daemon_mocks(off_config, updates)
    es_client_mock = connection_mock.get_es_client.return_value
    load_document_fetcher_mock = MagicMock(return_value=document_fetcher_mock)

    updates_wrapper = StopWhenExhausted(updates)
    stop_events: list[threading.Event] = []

    def _install(stop_event):
        stop_events.append(stop_event)
        updates_wrapper.stop_event = stop_event

    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher", load_document_fetcher_mock),
        patch(
            "app.updates.get_new_updates",
            MagicMock(side_effect=lambda *args, **kwargs: iter(updates_wrapper)),
        ),
        patch("app.updates._install_signal_handlers", _install),
    ):
        run_with_timeout(run_update_daemon, default_global_config)

    # Assertions
    connection_mock.get_es_client.assert_called()
    connection_mock.get_redis_client.assert_called()
    load_document_fetcher_mock.assert_called_once_with(off_config)
    # only three first elements are indexed
    assert len(es_client_mock.index.mock_calls) == 3
    for i, mock_call in enumerate(es_client_mock.index.mock_calls):
        assert mock_call.args == ()
        kwargs = mock_call.kwargs
        assert set(kwargs.keys()) == {"index", "body", "id"}
        assert kwargs["id"] == str(i + 1)
        assert kwargs["body"]["code"] == str(i + 1)
        assert isinstance(kwargs["body"]["last_indexed_datetime"], str)
    # one element removed
    assert len(es_client_mock.delete.mock_calls) == 1
    mock_call = es_client_mock.delete.mock_calls[0]
    assert mock_call.args == ()
    kwargs = mock_call.kwargs
    assert set(kwargs.keys()) == {"index", "id"}
    assert kwargs["id"] == "4"
    # the checkpoint is moved after every handled event, including the
    # skipped ones and the denylisted document
    set_calls = [c.args for c in redis_client_mock.set.mock_calls]
    assert [c[1] for c in set_calls] == [u[2] for u in updates]
    assert all(
        c[0] == "searchalicious:checkpoint:product_updates_off:openfoodfacts"
        for c in set_calls
    )


def test_run_update_daemon_handles_skipped_events(default_global_config: Config):
    """A skipped event (None result) is checkpointed without being indexed"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, es_client_mock, redis_client_mock = make_daemon_mocks(
        off_config, []
    )
    updates = [
        ("product_updates_off", None, "1629878400000-0", None),
        (
            "product_updates_off",
            1629878400001,
            "1629878400001-0",
            FetcherResult(
                status=FetcherStatus.FOUND, document={"code": "1", "name": "Document 1"}
            ),
        ),
    ]

    run_daemon_for_test(
        default_global_config, off_config, updates, connection_mock=connection_mock
    )

    # the skipped event did not reach Elasticsearch...
    es_client_mock.index.assert_called_once()
    # ...but it was checkpointed, and the daemon went on with the next event
    set_calls = [c.args for c in redis_client_mock.set.mock_calls]
    assert [c[1] for c in set_calls] == [
        "1629878400000-0",
        "1629878400001-0",
    ]


def test_run_update_daemon_retries_transient_errors(default_global_config: Config):
    """An Elasticsearch outage must not make the daemon skip an event"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, _, _ = make_daemon_mocks(off_config, [])
    es_client_mock = connection_mock.get_es_client.return_value
    # first attempt fails with a transient error, second one succeeds
    es_client_mock.index.side_effect = [
        elasticsearch.TransportError("unavailable"),
        None,
    ]
    updates = [
        (
            "product_updates_off",
            1629878400000,
            "1629878400000-0",
            FetcherResult(
                status=FetcherStatus.FOUND, document={"code": "1", "name": "Document 1"}
            ),
        ),
    ]

    with patch("app.updates.retry_delay", MagicMock(return_value=0)):
        run_daemon_for_test(
            default_global_config, off_config, updates, connection_mock=connection_mock
        )

    assert es_client_mock.index.call_count == 2


def test_run_update_daemon_retries_fetcher_retry_status(
    default_global_config: Config,
):
    """A RETRY result must be retried from the checkpoint, not skipped"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, es_client_mock, redis_client_mock = make_daemon_mocks(
        off_config, []
    )
    stream_id = "1629878400000-0"
    calls: list[int] = []
    STOP_EVENTS.clear()

    def get_new_updates_side_effect(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:

            def _retry():
                yield (
                    "product_updates_off",
                    1629878400000,
                    stream_id,
                    FetcherResult(status=FetcherStatus.RETRY, document=None),
                )

            return _retry()

        def _success():
            yield (
                "product_updates_off",
                1629878400000,
                stream_id,
                FetcherResult(
                    status=FetcherStatus.FOUND,
                    document={"code": "1", "name": "Document 1"},
                ),
            )
            STOP_EVENTS[-1].set()

        return _success()

    get_new_updates_mock = MagicMock(side_effect=get_new_updates_side_effect)
    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher", MagicMock()),
        patch("app.updates.get_new_updates", get_new_updates_mock),
        patch("app.updates._install_signal_handlers", _install_stop_after_first_read),
        patch("app.updates.retry_delay", MagicMock(return_value=0)),
    ):
        run_with_timeout(run_update_daemon, default_global_config)

    # the reader was rebuilt after the RETRY...
    assert get_new_updates_mock.call_count == 2
    # ...the event was indexed once, and only the successful attempt was
    # checkpointed
    assert es_client_mock.index.call_count == 1
    set_calls = [c.args for c in redis_client_mock.set.mock_calls]
    assert set_calls == [
        ("searchalicious:checkpoint:product_updates_off:openfoodfacts", stream_id)
    ]


@pytest.mark.parametrize(
    "es_exception",
    [
        elasticsearch.ConflictError("conflict", api_meta_response(409), {}),
        elasticsearch.BadRequestError("bad", api_meta_response(400), {}),
        elasticsearch.SerializationError("malformed"),
    ],
)
def test_run_update_daemon_skips_non_retryable_errors(
    es_exception, default_global_config: Config
):
    """A document rejected by Elasticsearch must be skipped, not block the stream"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, _, redis_client_mock = make_daemon_mocks(off_config, [])
    es_client_mock = connection_mock.get_es_client.return_value
    es_client_mock.index.side_effect = [
        es_exception,
        None,
    ]
    updates = [
        (
            "product_updates_off",
            1629878400000,
            "1629878400000-0",
            FetcherResult(
                status=FetcherStatus.FOUND,
                document={"code": "invalid", "name": "Invalid"},
            ),
        ),
        (
            "product_updates_off",
            1629878400001,
            "1629878400001-0",
            FetcherResult(
                status=FetcherStatus.FOUND, document={"code": "2", "name": "Document 2"}
            ),
        ),
    ]

    run_daemon_for_test(
        default_global_config, off_config, updates, connection_mock=connection_mock
    )

    # the first document failed once and was skipped, the second one indexed
    assert es_client_mock.index.call_count == 2
    set_calls = [c.args for c in redis_client_mock.set.mock_calls]
    assert [c[1] for c in set_calls] == ["1629878400000-0", "1629878400001-0"]


def test_run_update_daemon_cold_start_from_last_indexed_document(
    default_global_config: Config,
):
    """Without a checkpoint, start from the newest indexed document"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, _, redis_client_mock = make_daemon_mocks(off_config, [])
    # no checkpoint yet
    redis_client_mock.get.return_value = None
    STOP_EVENTS.clear()
    get_new_updates_mock = MagicMock(side_effect=empty_updates_then_stop)

    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher", MagicMock()),
        patch("app.updates.get_new_updates", get_new_updates_mock),
        patch(
            "app.updates.get_last_indexed_timestamp_ms",
            MagicMock(return_value=1629878400999),
        ),
        # stop the daemon after the (empty) stream was read once
        patch("app.updates._install_signal_handlers", _install_stop_after_first_read),
    ):
        run_with_timeout(run_update_daemon, default_global_config)

    # the derived position is passed to the reader and persisted
    assert get_new_updates_mock.call_args.kwargs["min_ids"] == {
        "product_updates_off": "1629878400999-0"
    }
    redis_client_mock.set.assert_called_once_with(
        "searchalicious:checkpoint:product_updates_off:openfoodfacts", "1629878400999-0"
    )


def test_run_update_daemon_waits_for_empty_index_to_be_populated(
    default_global_config: Config,
):
    """Without a checkpoint nor data, wait for the index instead of starting"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, _, redis_client_mock = make_daemon_mocks(off_config, [])
    redis_client_mock.get.return_value = None
    STOP_EVENTS.clear()
    get_new_updates_mock = MagicMock(side_effect=empty_updates_then_stop)

    # the index stays empty: the daemon must not start the reader
    def _install_and_stop(stop_event):
        # stop the daemon while it waits for the index
        stop_event.set()

    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher", MagicMock()),
        patch("app.updates.get_new_updates", get_new_updates_mock),
        patch(
            "app.updates.get_last_indexed_timestamp_ms", MagicMock(return_value=None)
        ),
        patch("app.updates._install_signal_handlers", _install_and_stop),
        patch("app.updates.retry_delay", MagicMock(return_value=0)),
    ):
        run_with_timeout(run_update_daemon, default_global_config)

    # the reader was never started: events published before the import must
    # not be silently skipped
    get_new_updates_mock.assert_not_called()
    redis_client_mock.set.assert_not_called()


def test_wait_for_start_position_waits_until_the_index_is_populated(
    default_global_config: Config,
):
    """The position is only derived once the index has a document"""
    redis_client_mock = MagicMock()
    redis_client_mock.get.return_value = None
    stop_event = threading.Event()
    # first two checks see an empty index, then the import has run
    timestamp_mock = MagicMock(side_effect=[None, None, 1629878400999])

    with (
        patch("app.updates.get_last_indexed_timestamp_ms", timestamp_mock),
        patch("app.updates.retry_delay", MagicMock(return_value=0)),
    ):
        positions = wait_for_start_positions(
            redis_client_mock,
            MagicMock(),
            {"product_updates_off": default_global_config.indices["off"]},
            stop_event,
        )

    assert positions == {"product_updates_off": "1629878400999-0"}
    assert timestamp_mock.call_count == 3
    # the checkpoint is persisted once the position is known
    redis_client_mock.set.assert_called_once_with(
        "searchalicious:checkpoint:product_updates_off:openfoodfacts",
        "1629878400999-0",
    )


def test_wait_for_start_position_stops_waiting(default_global_config: Config):
    """A stop request interrupts the wait for the index"""
    redis_client_mock = MagicMock()
    redis_client_mock.get.return_value = None
    stop_event = threading.Event()
    stop_event.set()

    with patch(
        "app.updates.get_last_indexed_timestamp_ms", MagicMock(return_value=None)
    ):
        positions = wait_for_start_positions(
            redis_client_mock,
            MagicMock(),
            {"product_updates_off": default_global_config.indices["off"]},
            stop_event,
        )

    assert positions is None
    redis_client_mock.set.assert_not_called()


def test_wait_for_start_position_resumes_from_checkpoint(
    default_global_config: Config,
):
    """An existing checkpoint is used without querying the index"""
    redis_client_mock = MagicMock()
    redis_client_mock.get.return_value = "1629878399999-0"
    timestamp_mock = MagicMock()

    with patch("app.updates.get_last_indexed_timestamp_ms", timestamp_mock):
        positions = wait_for_start_positions(
            redis_client_mock,
            MagicMock(),
            {"product_updates_off": default_global_config.indices["off"]},
            threading.Event(),
        )

    assert positions == {"product_updates_off": "1629878399999-0"}
    timestamp_mock.assert_not_called()


def with_second_index(config: Config) -> Config:
    """Return the configuration with a second index, fed by its own stream"""
    off = config.indices["off"]
    flavour = off.model_copy(
        deep=True,
        update={
            "index": off.index.model_copy(update={"name": "flavour"}),
            "redis_stream_name": "product_updates_flavour",
        },
    )
    return Config(indices={"off": off, "flavour": flavour}, default_index="off")


def test_run_update_daemon_reads_all_streams(default_global_config: Config):
    """Each stream feeds its own index, and has its own checkpoint"""
    config = with_second_index(default_global_config)
    off_config = config.indices["off"]
    connection_mock, es_client_mock, redis_client_mock = make_daemon_mocks(
        off_config, []
    )
    updates = [
        (
            "product_updates_off",
            1629878400000,
            "1629878400000-0",
            FetcherResult(status=FetcherStatus.FOUND, document={"code": "1"}),
        ),
        (
            "product_updates_flavour",
            1629878400001,
            "1629878400001-0",
            FetcherResult(status=FetcherStatus.FOUND, document={"code": "2"}),
        ),
    ]

    run_daemon_for_test(config, off_config, updates, connection_mock=connection_mock)

    assert [
        (c.kwargs["index"], c.kwargs["id"]) for c in es_client_mock.index.call_args_list
    ] == [("openfoodfacts", "1"), ("flavour", "2")]
    assert [c.args for c in redis_client_mock.set.call_args_list] == [
        (
            "searchalicious:checkpoint:product_updates_off:openfoodfacts",
            "1629878400000-0",
        ),
        (
            "searchalicious:checkpoint:product_updates_flavour:flavour",
            "1629878400001-0",
        ),
    ]


def test_run_update_daemon_reads_a_stream_once_its_index_is_populated(
    default_global_config: Config,
):
    """An empty index does not delay the others, and is read once populated"""
    config = with_second_index(default_global_config)
    connection_mock, _, redis_client_mock = make_daemon_mocks(config.indices["off"], [])
    # only the first index has a checkpoint
    redis_client_mock.get.side_effect = lambda key: (
        None if key.endswith(":flavour") else "1629878399999-0"
    )
    # empty at startup, still empty at the first check, then imported
    timestamp_mock = MagicMock(side_effect=[None, None, 1629878400999])
    reads: list[dict[str, str]] = []
    STOP_EVENTS.clear()

    def xread(streams, **kwargs):
        reads.append(dict(streams))
        if len(streams) == 2:
            STOP_EVENTS[-1].set()
        return []

    redis_client_mock.xread.side_effect = xread

    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher", MagicMock()),
        patch("app.updates.get_last_indexed_timestamp_ms", timestamp_mock),
        patch("app.updates._install_signal_handlers", _install_stop_after_first_read),
        patch("app.updates.retry_delay", MagicMock(return_value=0)),
    ):
        run_with_timeout(run_update_daemon, config)

    # read alone while the second index is empty, then with it
    assert reads == [
        {"product_updates_off": "1629878399999-0"},
        {"product_updates_off": "1629878399999-0"},
        {
            "product_updates_off": "1629878399999-0",
            "product_updates_flavour": "1629878400999-0",
        },
    ]
    state_keys = {c.args[0] for c in redis_client_mock.hset.mock_calls if c.args}
    assert state_keys == {
        "searchalicious:updates_state:product_updates_off:openfoodfacts",
        "searchalicious:updates_state:product_updates_flavour:flavour",
    }


def test_waiting_streams_are_checked_with_a_backoff(default_global_config: Config):
    """A stream that is not ready is not checked after each read"""
    waiting = {"product_updates_off": default_global_config.indices["off"]}
    clock = FakeClock()
    waiting_streams = WaitingStreams(clock=clock)
    get_positions = MagicMock(return_value={})

    with (
        patch("app.updates.get_start_positions", get_positions),
        patch("app.updates.retry_delay", lambda attempt: 10 * (attempt + 1)),
    ):
        # too early, until the first delay has elapsed
        assert waiting_streams.find_ready(MagicMock(), MagicMock(), waiting) == {}
        clock.now += 9
        waiting_streams.find_ready(MagicMock(), MagicMock(), waiting)
        get_positions.assert_not_called()
        clock.now += 1
        waiting_streams.find_ready(MagicMock(), MagicMock(), waiting)
        assert get_positions.call_count == 1
        # the next check waits longer
        clock.now += 19
        waiting_streams.find_ready(MagicMock(), MagicMock(), waiting)
        assert get_positions.call_count == 1
        clock.now += 1
        waiting_streams.find_ready(MagicMock(), MagicMock(), waiting)
        assert get_positions.call_count == 2


def test_run_update_daemon_restarts_reader_after_redis_error(
    default_global_config: Config,
):
    """A Redis error while reading must restart the reader from the checkpoint"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, _, redis_client_mock = make_daemon_mocks(off_config, [])
    calls: list[int] = []

    def failing_then_empty(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise redis_exceptions.ConnectionError("redis is gone")
        # stop the daemon after the rebuild
        STOP_EVENTS[-1].set()
        return iter([])

    STOP_EVENTS.clear()
    get_new_updates_mock = MagicMock(side_effect=failing_then_empty)
    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher", MagicMock()),
        patch("app.updates.get_new_updates", get_new_updates_mock),
        patch("app.updates._install_signal_handlers", _install_stop_after_first_read),
        patch("app.updates.retry_delay", MagicMock(return_value=0)),
    ):
        run_with_timeout(run_update_daemon, default_global_config)

    # the reader was rebuilt once, from the persisted checkpoint
    assert len(calls) == 2
    assert get_new_updates_mock.call_args.kwargs["min_ids"] == {
        "product_updates_off": "1629878399999-0"
    }
    # the Elasticsearch client was reopened after the failure
    assert connection_mock.get_es_client.call_count >= 2


def test_run_update_daemon_raises_non_retryable_reader_error(
    default_global_config: Config,
):
    """A non-retryable error while reading must stop the daemon"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, _, _ = make_daemon_mocks(off_config, [])

    def raising(*args, **kwargs):
        raise ValueError("a bug")

    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher", MagicMock()),
        patch("app.updates.get_new_updates", MagicMock(side_effect=raising)),
        patch("app.updates._install_signal_handlers", _install_stop_after_first_read),
    ):
        with pytest.raises(ValueError, match="a bug"):
            run_with_timeout(run_update_daemon, default_global_config)


def test_track_event_returns_plain_stream_id():
    """The cursor is the event ID itself: XREAD is already exclusive"""
    stream_id = "1629878400001-0"
    processor = MagicMock()
    processor.from_result.return_value = FetcherResult(
        status=FetcherStatus.FOUND, document={"_id": "1", "code": "1"}
    )
    redis_client = MagicMock()
    es_client = MagicMock()

    cursor = index_result_and_track_event(
        redis_client,
        es_client,
        "product_updates_off",
        stream_id,
        FetcherResult(status=FetcherStatus.FOUND, document={"code": "1"}),
        processor,
        "openfoodfacts",
        threading.Event(),
    )

    assert cursor == stream_id
    es_client.index.assert_called_once_with(
        index="openfoodfacts", body={"code": "1"}, id="1"
    )
    redis_client.set.assert_called_once_with(
        "searchalicious:checkpoint:product_updates_off:openfoodfacts", stream_id
    )


def test_is_retryable_error():
    """Transient errors are retried, document-level errors are not"""
    # the fetcher asked for a retry
    assert is_retryable_error(TransientFetcherError("retry"))
    # Elasticsearch transient errors
    assert is_retryable_error(elasticsearch.ConnectionError("boom"))
    assert is_retryable_error(elasticsearch.ConnectionTimeout("timeout"))
    assert is_retryable_error(elasticsearch.TransportError("unavailable"))
    assert is_retryable_error(
        elasticsearch.ApiError("too many requests", api_meta_response(429), "body")
    )
    # NotFoundError and ConflictError are subclasses
    # of ApiError but must notbe retried if it's for a document
    assert not is_retryable_error(
        NotFoundError("not found", api_meta_response(404), {"result": "not_found"})
    )
    # but retried if it's a missing index
    assert is_retryable_error(
        NotFoundError(
            "not found", api_meta_response(404), {"error": {"type": "not_found"}}
        )
    )
    assert not is_retryable_error(
        elasticsearch.ConflictError("conflict", api_meta_response(409), {})
    )
    assert not is_retryable_error(
        elasticsearch.BadRequestError("bad", api_meta_response(400), {})
    )
    # Redis transient errors
    assert is_retryable_error(redis_exceptions.ConnectionError("boom"))
    assert is_retryable_error(redis_exceptions.TimeoutError("slow"))
    assert is_retryable_error(redis_exceptions.BusyLoadingError("loading"))
    # other errors
    assert not is_retryable_error(ValueError("bug"))
    assert not is_retryable_error(redis_exceptions.ResponseError("wrong type"))


def test_retry_delay():
    """The delay doubles and is capped, with a bounded jitter"""
    with patch("app.updates.random.uniform", MagicMock(return_value=0)):
        assert retry_delay(0) == 1.0
        assert retry_delay(1) == 2.0
        assert retry_delay(2) == 4.0
        # capped
        assert retry_delay(20) == 60.0
        # an index can stay empty, or a service be down, for a very long time
        assert retry_delay(10_000) == 60.0
    # jitter is applied in both directions and never negative
    with patch("app.updates.random.uniform", MagicMock(return_value=0.2)):
        assert retry_delay(0) == 1.2
    with patch("app.updates.random.uniform", MagicMock(return_value=-0.2)):
        assert retry_delay(0) == 0.8
    with patch("app.updates.random.uniform", MagicMock(return_value=-1)):
        assert retry_delay(0) >= 0


class FakeClock:
    """A manually advanced clock"""

    def __init__(self, now: float = 0.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_recorder(interval: float = 10.0):
    redis_client = MagicMock()
    clock = FakeClock()
    recorder = UpdatesStateRecorder(
        redis_client, "stream", "off", interval=interval, clock=clock
    )
    return recorder, redis_client, clock


def state_writes(redis_client) -> list[dict]:
    """Return the mapping of each hset call on the updates state key"""
    return [c.kwargs["mapping"] for c in redis_client.hset.mock_calls]


def test_recorder_writes_once_per_interval():
    """Writes are throttled: intermediate states are skipped"""
    recorder, redis_client, clock = make_recorder(interval=10.0)

    recorder.set("1000-0", 5)
    assert state_writes(redis_client) == [
        {"last_read_id": "1000-0", "pending_events": 5}
    ]

    clock.advance(1)
    recorder.set("1001-0", 4)
    clock.advance(1)
    recorder.add_pending(-1)
    # still within the interval: nothing written
    assert len(state_writes(redis_client)) == 1

    clock.advance(9)
    recorder.set("1002-0", 2)
    assert state_writes(redis_client)[-1] == {
        "last_read_id": "1002-0",
        "pending_events": 2,
    }
    assert len(state_writes(redis_client)) == 2


def test_recorder_flush_bypasses_throttle():
    """The idle flush writes the latest value whatever the throttle says"""
    recorder, redis_client, clock = make_recorder(interval=10.0)
    recorder.set("1000-0", 3)
    recorder.add_pending(-3)

    recorder.flush()

    assert state_writes(redis_client)[-1] == {
        "last_read_id": "1000-0",
        "pending_events": 0,
    }


def test_recorder_flush_if_due_respects_throttle():
    recorder, redis_client, clock = make_recorder(interval=10.0)
    recorder.set("1000-0", 1)
    recorder.pending_events = 0
    recorder.flush_if_due()
    assert len(state_writes(redis_client)) == 1

    clock.advance(10)
    recorder.flush_if_due()
    assert len(state_writes(redis_client)) == 2


def test_recorder_pending_never_negative():
    recorder, _, _ = make_recorder()
    recorder.add_pending(-1)
    assert recorder.pending_events == 0


def test_recorder_ignores_redis_errors():
    """Recording the state is informational: a failure must not propagate"""
    redis_client = MagicMock()
    redis_client.hset.side_effect = RuntimeError("redis is down")
    recorder = UpdatesStateRecorder(redis_client, "stream", "off", clock=FakeClock())

    recorder.set("1000-0", 1)
    recorder.flush()

    # the failure is not remembered as a successful write
    assert recorder._last_write is None


def test_run_update_daemon_records_processing_state(
    default_global_config: Config,
):
    """The daemon records the last read ID and the pending count"""
    off_config: IndexConfig = default_global_config.indices["off"]
    connection_mock, _, redis_client_mock = make_daemon_mocks(off_config, [])
    updates = [
        (
            "product_updates_off",
            1629878400000,
            "1629878400000-0",
            FetcherResult(status=FetcherStatus.FOUND, document={"code": "1"}),
        ),
        (
            "product_updates_off",
            1629878400001,
            "1629878400001-0",
            FetcherResult(status=FetcherStatus.FOUND, document={"code": "2"}),
        ),
    ]

    run_daemon_for_test(
        default_global_config, off_config, updates, connection_mock=connection_mock
    )

    state_keys = {c.args[0] for c in redis_client_mock.hset.mock_calls if c.args}
    assert state_keys == {
        "searchalicious:updates_state:product_updates_off:openfoodfacts"
    }
    written = state_writes(redis_client_mock)
    # initial state: resuming from the checkpoint, nothing pending
    assert written[0] == {
        "last_read_id": "1629878399999-0",
        "pending_events": 0,
    }
    # the final flush records the last event read as a plain stream ID, which
    # is also the cursor used to read the next event
    assert written[-1]["last_read_id"] == "1629878400001-0"
    assert written[-1]["pending_events"] == 0


def test_get_new_updates_calls_on_batch_end():
    """The reader reports the end of a batch, including on an empty read"""
    from app._import import get_new_updates

    redis_client = MagicMock()
    redis_client.xread.return_value = []
    stop_event = threading.Event()

    def on_batch_end():
        stop_event.set()

    list(
        get_new_updates(
            redis_client,
            ["stream"],
            id_field_names={"stream": "id"},
            document_fetchers={},
            stop_event=stop_event,
            on_batch_end=on_batch_end,
        )
    )

    assert stop_event.is_set()


def test_run_update_daemon_reads_every_stream_with_its_priority(
    default_global_config: Config,
):
    off = default_global_config.indices["off"].model_copy(
        update={"redis_streams": [RedisStreamConfig(name="bulk", priority=1)]}
    )
    config = Config(indices={"off": off}, default_index="off")
    connection_mock, _, _ = make_daemon_mocks(off, [])
    stop_events: list[threading.Event] = []
    calls: list[tuple] = []

    def reader(redis_client, stream_names, **kwargs):
        calls.append((stream_names, kwargs["priorities"]))
        stop_events[-1].set()
        return iter([])

    with (
        patch("app.updates.connection", connection_mock),
        patch("app.updates.load_document_fetcher"),
        patch("app.updates.get_new_updates", reader),
        patch("app.updates._install_signal_handlers", stop_events.append),
    ):
        run_with_timeout(run_update_daemon, config)

    assert calls == [
        (["product_updates_off", "bulk"], {"product_updates_off": 0, "bulk": 1})
    ]
