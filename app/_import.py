"""Full import of a dataset into Elasticsearch.

This module also provides the helpers used to catch up with the Redis event
stream during an import, and the reader of the event stream itself
(:func:`get_new_updates`) which is shared with the update daemon
(see :mod:`app.updates`).
"""

import abc
import collections
import math
import threading
from datetime import datetime
from inspect import cleandoc as cd_
from multiprocessing import Pool
from pathlib import Path
from typing import Callable, Iterator, List, Tuple, cast

import tqdm
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk, parallel_bulk
from elasticsearch_dsl import Index
from redis import Redis

from app._types import FetcherResult, FetcherStatus, JSONType
from app.checkpoints import get_last_indexed_timestamp_ms
from app.config import IndexConfig, settings
from app.exceptions import TooManySynonymsSetsException
from app.indexing import (
    BaseTaxonomyPreprocessor,
    DocumentProcessor,
    generate_index_object,
    generate_taxonomy_index_object,
    wait_index_health,
)
from app.taxonomy import iter_taxonomies
from app.taxonomy_es import check_synonyms_sets_size, refresh_synonyms
from app.utils import connection, get_logger, load_class_object_from_string
from app.utils.io import jsonl_iter

logger = get_logger(__name__)


# redis-py expects the block timeout in milliseconds,
# settings.redis_reader_timeout is in seconds.
REDIS_READER_TIMEOUT = int(settings.redis_reader_timeout * 1000)


# Number of errors of an import process that are written in full in the log:
# an error is about 600 bytes, and there can be thousands of them
MAX_LOGGED_ERRORS = 10

# Share of the documents of a full import that can fail before the alias is no
# longer moved to the new index (the previous index then keeps serving).
DEFAULT_MAX_ERROR_RATIO = 0.05


def _error_kind(error: JSONType) -> str:
    """A short name for the kind of an error of an import, to count them.

    For an error of Elasticsearch bulk (`{"index": {"error": {"type": ...}}}`)
    this is like `index/document_parsing_exception`.
    """
    if not isinstance(error, dict) or not error:
        return "unknown"
    action, detail = next(iter(error.items()))
    reason = detail.get("error") if isinstance(detail, dict) else None
    if isinstance(reason, dict):
        reason = reason.get("type")
    elif isinstance(reason, str):
        # "TypeError: message" is of kind "TypeError"
        reason = reason.split(":", 1)[0]
    return f"{action}/{reason}" if reason else str(action)


class BaseDocumentFetcher(abc.ABC):
    def __init__(self, config: IndexConfig) -> None:
        self.config = config

    @abc.abstractmethod
    def fetch_document(self, stream_name: str, item: JSONType) -> FetcherResult:
        """Fetch a document using elements coming from a Redis stream.

        The Redis stream contains information about documents that were
        updated. This method must be overridden to fetch the full document
        using the information from the stream, and return it.

        :param stream_name: the name of the Redis stream
        :param item: the item from the Redis stream
        :return: the fetched document and a status that will pilot the action to be done
        """
        pass


def load_document_fetcher(config: IndexConfig) -> BaseDocumentFetcher:
    """Load the document fetcher class from the config.

    :param config: the index configuration to use
    :return: the initialized document fetcher
    """
    fetcher_cls = load_class_object_from_string(config.document_fetcher)
    return fetcher_cls(config)


# max number of entries to keep in memory for fetched_ids (see _add_fetched_id)
FETCHED_IDS_MAX = 10_000


def _add_fetched_id(
    fetched_ids: collections.OrderedDict[str, int],
    id_: str,
    timestamp: int,
) -> None:
    """Add a fetched ID to the OrderedDict and prune if necessary.

    :param fetched_ids: the OrderedDict of fetched IDs
      with the timestamp up to which they are up to date
    :param id_: the ID to add
    :param timestamp: the timestamp up to which the ID is up to date
    """
    fetched_ids[id_] = timestamp
    fetched_ids.move_to_end(id_)  # mark as recently used
    while len(fetched_ids) > FETCHED_IDS_MAX:
        fetched_ids.popitem(last=False)


def _fetch_redis_stream_item_document(
    timestamp_id: str,
    item: JSONType,
    id_field_name: str,
    fetched_ids: collections.OrderedDict[str, int],
    document_fetcher: BaseDocumentFetcher,
    redis_stream_name: str,
) -> tuple[int, FetcherResult] | None:
    """Fetches the document of a single item from a Redis stream.

    :param timestamp_id: the ID of the item in the Redis stream
    :param item: the item from the Redis stream
    :param id_field_name: the name of the field containing the ID
    :param fetched_ids: the IDs already fetched, with the timestamp up to
        which they are up to date
    :param document_fetcher: the document fetcher
    :param redis_stream_name: the name of the Redis stream
    :return: the timestamp (in milliseconds) and the fetched document, or
        ``None`` if the item should be skipped.
        Document that should be retried is returned
        with a ``FetcherStatus.RETRY`` status.
    """
    id_ = item.get(id_field_name)
    if id_ is None:
        logger.warning("Skipping item with no ID field %s: %s", id_field_name, item)
        return None
    logger.debug("Fetched ID: %s", id_)
    # Get the timestamp from the ID
    timestamp = int(timestamp_id.split("-")[0])
    # Avoid fetching the same ID repeatedly
    # As we read the latest document from the server,
    # It is useless to re-index the same document again
    # if the event is before the last indexing
    if id_ in fetched_ids and fetched_ids[id_] > timestamp:
        logger.debug(f"Skipping ID {id_} because it was already fetched")
        return None
    # use current timestamp - 500 ms
    # as a pessimistic timestamp of last index update
    # (to eventually account for clock differences between redis stream and our clock)
    # *1000 because python timestamp are in seconds,
    # redis in milliseconds
    fetched_time = math.floor(datetime.now().timestamp() * 1000) - 500
    result = document_fetcher.fetch_document(redis_stream_name, item)
    if result.status == FetcherStatus.REMOVED:
        # The removal may come from the event alone (e.g. a "deleted" action),
        # without looking at the document on the server. The last known state
        # for this ID is then the state at the event's timestamp, not at fetch
        # time: caching the fetch time would skip a later recreation event
        # when replaying the backlog, and the recreated document would be lost.
        _add_fetched_id(fetched_ids, id_, timestamp)
    elif result.status == FetcherStatus.SKIP or (
        result.status == FetcherStatus.FOUND and result.document is not None
    ):
        _add_fetched_id(fetched_ids, id_, fetched_time)
    if result.status == FetcherStatus.SKIP:
        logger.debug(f"Skipping ID {id_} because fetches stated to do so")
    elif result.status == FetcherStatus.RETRY:
        return timestamp, result
    elif result.status == FetcherStatus.REMOVED:
        return timestamp, result
    elif result.status == FetcherStatus.FOUND:
        if result.document is None:
            logger.error(f"Document is None for ID {id_}, while status is FOUND !")
        else:
            return timestamp, result
    else:
        logger.debug(f"Skipping ID {id_} due to status {result.status.name}")
    return None


def get_processed_since(
    redis_client: Redis,
    redis_stream_name: str,
    start_timestamp_ms: int,
    id_field_name: str,
    document_fetcher: BaseDocumentFetcher,
    batch_size: int = 100,
) -> Iterator[tuple[int, FetcherResult]]:
    """Fetches all the documents that have been processed since the given
    timestamp (using redis event stream).

    :param redis_client: the Redis client
    :param redis_stream_name: the name of the Redis stream to read from
    :param start_timestamp_ms: the timestamp to start from, in milliseconds
    :param id_field_name: the name of the field containing the ID
    :param document_fetcher: the document fetcher
    :param batch_size: the size of the batch to fetch, defaults to 100
    :yield: a tuple containing the timestamp (in milliseconds) and the document
    """
    # store fetched ids with a timestamp
    fetched_ids: collections.OrderedDict[str, int] = collections.OrderedDict()
    # We start from the given timestamp
    min_id = f"{start_timestamp_ms}-0"

    while True:
        logger.debug(
            "Fetching batch from Redis, stream %s, min_id %s, count %d",
            redis_stream_name,
            min_id,
            batch_size,
        )
        batch = redis_client.xrange(redis_stream_name, min=min_id, count=batch_size)
        if not batch:
            # We reached the end of the stream
            break

        batch = cast(list[tuple[str, dict]], batch)
        # We update the min_id to the last ID of the batch
        min_id = f"({batch[-1][0]}"
        for timestamp_id, item in batch:
            fetched = _fetch_redis_stream_item_document(
                timestamp_id,
                item,
                id_field_name,
                fetched_ids,
                document_fetcher,
                redis_stream_name,
            )
            if fetched is not None:
                timestamp, result = fetched
                if result.status == FetcherStatus.RETRY:
                    # If the fetcher wants to retry, we don't yield it yet
                    # and we don't update the fetched_ids timestamp
                    _id = item.get(id_field_name, "--unknown--")
                    logger.warning(
                        f"Should retry ID {_id} due to status RETRY, "
                        "but it's not yet implemented ! (in this phase)"
                    )
                    continue
                yield fetched


def get_new_updates(
    redis_client: Redis,
    stream_names: list[str],
    id_field_names: dict[str, str],
    document_fetchers: dict[str, BaseDocumentFetcher],
    min_ids: dict[str, str] | None = None,
    batch_size: int = 100,
    stop_event: threading.Event | None = None,
    on_batch_end: Callable[[], None] | None = None,
    on_batch_read: Callable[[str, list[tuple[str, dict]]], None] | None = None,
) -> Iterator[tuple[str, int | None, str, FetcherResult | None]]:
    """Reads new updates from Redis Stream, starting from the given positions.

    The function reads the stream in batches, and returns whenever there are
    no new updates for a while (see ``settings.redis_reader_timeout``), so that
    the caller can check its ``stop_event``.

    The stream cursor is only advanced in memory here: it is the caller's
    responsibility to persist the ID of the last *handled* event (see
    :func:`app.checkpoints.set_checkpoint`), so that a crash does not lose the
    events that were read but not processed yet. The in-memory cursor is what
    makes the generator move forward within a session.

    :param redis_client: the Redis client
    :param stream_names: the names of the Redis streams to read from
    :param id_field_names: the name of the field containing the ID for each
        stream
    :param document_fetchers: the document fetcher for each stream
    :param min_ids: the stream ID to start reading from, for each stream.
        Defaults to ``"$"`` (only new events) for streams not specified.
    :param batch_size: the size of the batch to fetch, defaults to 100.
    :param stop_event: if provided, the generator returns when this event is
        set (checked after each batch and each read timeout).
    :param on_batch_end: if provided, called each time a batch coming from a
        single ``xread`` has been fully consumed (also when the read timed out
        without any new event), i.e. when the stream is quiet for now.
    :param on_batch_read: if provided, called each time a batch coming from a
        single ``xread`` has been read (before processing the entries).
        with the stream name and the list of read entries.
    :yield: a tuple containing the stream name, the timestamp (in
        milliseconds), the stream ID and the document.
        In case the document is not to be processed,
        the timestamp and document are ``None``.
    """
    # for each stream store fetched ids with a timestamp
    fetched_ids: dict[str, collections.OrderedDict[str, int]] = collections.defaultdict(
        collections.OrderedDict
    )
    # We start from the last ID, or from "$" (only new events) if unknown.
    min_ids = {
        stream_name: (min_ids or {}).get(stream_name, "$")
        for stream_name in stream_names
    }
    while not (stop_event is not None and stop_event.is_set()):
        logger.debug(
            "Listening to new updates from streams %s (ID: %s)", stream_names, min_ids
        )
        raw_response = redis_client.xread(
            streams=cast(dict, min_ids), block=REDIS_READER_TIMEOUT, count=batch_size
        )
        # The response is a list of tuples (stream_name, batch).
        # It is empty when the block timeout expired without any new event.
        response = cast(List[Tuple[str, List[Tuple[str, dict]]]], raw_response)

        for stream_name, batch in response:
            if on_batch_read is not None:
                on_batch_read(stream_name, batch)
            id_field_name = id_field_names[stream_name]
            document_fetcher = document_fetchers[stream_name]
            # Note: the in-memory cursor is advanced *before* yielding an entry,
            # because the caller may rebuild the generator after an error.
            # XREAD returns the entries strictly after the given ID, so the ID
            # of the last read entry is the cursor for the next read. The caller
            # resets the cursor to the last persisted checkpoint when it
            # rebuilds the generator, which guarantees that no entry is skipped.
            for timestamp_id, item in batch:
                min_ids[stream_name] = timestamp_id
                fetched = _fetch_redis_stream_item_document(
                    timestamp_id,
                    item,
                    id_field_name,
                    fetched_ids[stream_name],
                    document_fetcher,
                    stream_name,
                )
                if fetched is not None:
                    timestamp, result = fetched
                    yield stream_name, timestamp, timestamp_id, result
                else:
                    yield stream_name, None, timestamp_id, None

        if on_batch_end is not None:
            on_batch_end()


def get_document_dict(
    processor: DocumentProcessor, result: FetcherResult, index_name: str
) -> JSONType | None:
    """Return the document dict suitable for a bulk insert operation."""
    if result.document is None:
        return None
    result = processor.from_result(result)
    document = result.document
    if not document:
        return None
    elif result.status == FetcherStatus.FOUND:
        _id = document.pop("_id")
        return {"_source": document, "_index": index_name, "_id": _id}
    elif result.status == FetcherStatus.REMOVED:
        return {
            "_op_type": "delete",
            "_index": index_name,
            "_id": document["_id"],
        }
    else:
        return None


def gen_documents(
    processor: DocumentProcessor,
    file_path: Path,
    next_index: str,
    num_items: int | None,
    num_processes: int,
    process_num: int,
    gen_document_errors: list[dict[str, str | None]] | None = None,
):
    """Generate documents to index for process number process_num

    We chunk documents based on document num % process_num

    A document that can not be prepared is skipped, and described
    in `gen_document_errors` (if provided) by its id (if known)
    and the error.
    """
    id_field_name = processor.config.index.id_field_name
    for i, row in enumerate(tqdm.tqdm(jsonl_iter(file_path))):
        if num_items is not None and i >= num_items:
            break
        # Only get the relevant
        if i % num_processes != process_num:
            continue

        try:
            document_dict = get_document_dict(
                processor,
                FetcherResult(status=FetcherStatus.FOUND, document=row),
                next_index,
            )
        except Exception as e:
            if gen_document_errors is not None:
                gen_document_errors.append(
                    {
                        "id": (
                            str(row[id_field_name])
                            if isinstance(row, dict) and id_field_name in row
                            else None
                        ),
                        "error": f"{type(e).__name__}: {e}",
                    }
                )
            continue
        if not document_dict:
            continue
        yield document_dict


def gen_taxonomy_documents(
    config: IndexConfig, next_index: str, supported_langs: set[str]
):
    """Generator for taxonomy documents in Elasticsearch.

    :param taxonomy_config: the taxonomy configuration
    :param next_index: the index to write to
    :param supported_langs: a set of supported languages
    :yield: a dict with the document to index, compatible with ES bulk API
    """
    taxonomy_config = config.taxonomy
    preprocessor: BaseTaxonomyPreprocessor | None = None
    if taxonomy_config.preprocessor:
        preprocessor_cls = load_class_object_from_string(taxonomy_config.preprocessor)
        preprocessor = preprocessor_cls(config)
    for taxonomy in tqdm.tqdm(iter_taxonomies(taxonomy_config)):
        for node in taxonomy.iter_nodes():
            if preprocessor:
                result = preprocessor.preprocess(taxonomy, node)
                if result.status != FetcherStatus.FOUND or result.node is None:
                    continue  # skip this entry
                node = result.node
            names = {
                lang: lang_name
                for lang, lang_name in node.names.items()
                if lang in supported_langs and lang_name
            }
            synonyms: dict[str, set[str]] = {
                lang: set(node.synonyms.get(lang) or [])
                for lang in node.synonyms
                if lang in supported_langs
            }
            for lang, lang_name in names.items():
                if lang_name:
                    synonyms.setdefault(lang, set()).add(lang_name)
            # put the name as first synonym and order  by length
            synonyms_list: dict[str, list[str]] = {}
            for lang, lang_synonyms in synonyms.items():
                filtered_synonyms = filter(lambda s: s, lang_synonyms)
                synonyms_list[lang] = sorted(
                    filtered_synonyms,
                    key=lambda s: 0 if s == names.get(lang) else len(s),
                )
            yield {
                "_index": next_index,
                "_source": {
                    "id": node.id,
                    "taxonomy_name": taxonomy.name,
                    "name": names,
                    "synonyms": {
                        lang: {
                            "input": lang_synonyms,
                            "weight": max(100 - len(node.id), 0),
                        }
                        for lang, lang_synonyms in synonyms_list.items()
                    },
                },
            }


def update_alias(es_client: Elasticsearch, next_index: str, index_alias: str):
    """Point the alias to the newly created index.

    :param es_client: the Elasticsearch client
    :param next_index: the index to point to
    :param index_alias: the alias to update
    """
    es_client.indices.update_aliases(
        actions=[
            {
                "remove": {
                    "alias": index_alias,
                    "index": f"{index_alias}-*",
                }
            },
            {"add": {"alias": index_alias, "index": next_index}},
        ]
    )


def get_alias(es_client: Elasticsearch, index_name: str):
    """Get the current index pointed by the alias."""
    resp = es_client.indices.get_alias(name=index_name)
    resp = list(resp.keys())
    if len(resp) == 0:
        return None
    return resp[0]


def import_parallel(
    config: IndexConfig,
    file_path: Path,
    next_index: str,
    num_items: int | None,
    num_processes: int,
    process_num: int,
):
    """One task of import.

    :param Path file_path: the JSONL file to read
    :param str next_index: the index to write to
    :param int num_items: max number of items to import, default to no limit
    :param int num_processes: total number of processes
    :param int process_num: the index of the process
        (from 0 to num_processes - 1)
    """
    processor = DocumentProcessor(config)
    # open a connection for this process
    es = connection.get_es_client(request_timeout=120, retry_on_timeout=True)
    # the documents that could not be prepared (they are skipped)
    gen_document_errors: list[dict[str, str | None]] = []
    # Note that bulk works better than parallel bulk for our usecase.
    # The preprocessing in this file is non-trivial, so it's better to
    # parallelize that. If we then do parallel_bulk here, this causes queueing
    # and a lot of memory usage in the importer process.
    success, errors = bulk(
        es,
        gen_documents(
            processor,
            file_path,
            next_index,
            num_items,
            num_processes,
            process_num,
            gen_document_errors,
        ),
        raise_on_error=False,
    )
    # skipped documents are errors too: report them with the indexing ones,
    # so that they are logged and counted
    all_errors = [
        *cast(list, errors),
        *({"document_preparation_error": error} for error in gen_document_errors),
    ]
    return process_num, success, all_errors


def import_taxonomies(config: IndexConfig, next_index: str):
    """Import taxonomies into Elasticsearch.

    A single taxonomy index is used to store all taxonomy items.

    :param config: the index configuration to use
    :param next_index: the index to write to
    """
    es = connection.current_es_client()
    # Note that bulk works better than parallel bulk for our usecase.
    # The preprocessing in this file is non-trivial, so it's better to
    # parallelize that. If we then do parallel_bulk
    # here, this causes queueing and a lot of memory usage in the importer
    # process.
    success, errors = bulk(
        es,
        gen_taxonomy_documents(
            config, next_index, supported_langs=set(config.supported_langs)
        ),
        raise_on_error=False,
    )
    # `success` is a count: it is not zero when only some documents failed
    if errors:
        logger.error(
            "Encountered %d errors while importing taxonomies "
            "(%d documents indexed): %s",
            len(errors),
            success,
            errors,
        )


def get_redis_products(
    stream_name: str,
    processor: DocumentProcessor,
    fetcher: BaseDocumentFetcher,
    index: str,
    id_field_name: str,
    last_updated_timestamp_ms: int,
    errors: list[Exception] | None = None,
):
    """Fetch IDs of documents to update from Redis.

    :param stream_name: the name of the Redis stream to read from
    :param processor: the document processor to use to process the documents
    :param fetcher: the document fetcher to use to fetch the documents from
        the document ID
    :param index: the index to write to
    :param id_field_name: the name of the ID field in the document
    :param last_updated_timestamp_ms: the timestamp of the last update in ms
    """
    logger.info("Processing redis updates since %s", last_updated_timestamp_ms)
    redis_client = connection.get_redis_client()
    processed = 0
    for _, result in get_processed_since(
        redis_client,
        stream_name,
        last_updated_timestamp_ms,
        id_field_name,
        document_fetcher=fetcher,
    ):
        try:
            document_dict = get_document_dict(processor, result, index)
            if document_dict:
                yield document_dict
        except Exception as e:
            if errors is not None:
                errors.append(e)
        processed += 1
    logger.info("Processed %d updates from Redis", processed)


def get_redis_updates(es_client: Elasticsearch, index: str, config: IndexConfig) -> int:
    """Fetch updates from Redis and index them.

    :param index: the index to write to
    :param config: the index configuration to use
    :return: the number of errors encountered
    """
    if config.redis_stream_name is None:
        logger.info(f"Redis updates are disabled for index {index}")
        return 0

    processor = DocumentProcessor(config)
    fetcher = load_document_fetcher(config)
    # Ensure all documents are searchable after the import
    Index(index, using=es_client).refresh()
    last_updated_timestamp_ms = get_last_indexed_timestamp_ms(
        es_client, index, config.index.last_modified_field_name
    )
    if last_updated_timestamp_ms is None:
        # Nothing says from where to catch up. Skipping would silently lose the
        # updates since the dump, and the alias would then point to this index.
        raise RuntimeError(
            f"Cannot catch up on Redis updates: no document with a "
            f"{config.index.last_modified_field_name} in index {index} "
            "(is the import empty?). "
            "Use --skip-updates to import without them."
        )
    id_field_name = config.index.id_field_name
    # Since this is only done by a single process, we can use parallel_bulk
    num_errors = 0
    document_gen_errors: list[Exception] = []
    for success, info in parallel_bulk(
        es_client,
        get_redis_products(
            config.redis_stream_name,
            processor,
            fetcher,
            index,
            id_field_name,
            last_updated_timestamp_ms,
            document_gen_errors,
        ),
        # a product created then deleted after the dump is absent from the index
        ignore_status=404,
    ):
        if not success:
            if "delete" in info and info["delete"].get("status") == 404:
                # nothing to remove, not an error
                continue
            logger.warning("A document failed: %s", info)
            num_errors += 1
    for error in document_gen_errors:
        logger.error("A document failed: %s", error)
    num_errors += len(document_gen_errors)
    return num_errors


def _refuse_new_index(
    num_indexed: int, num_errors: int, max_error_ratio: float
) -> str | None:
    """Tell why the new index of a full import must not replace the current one.

    :param num_indexed: the number of documents indexed
    :param num_errors: the number of documents that failed
    :param max_error_ratio: the share of failed documents that is accepted
    :return: the reason, or None if the new index can be used
    """
    if num_indexed == 0:
        return "no document was indexed"
    num_documents = num_indexed + num_errors
    ratio = num_errors / num_documents
    if ratio > max_error_ratio:
        return (
            f"{num_errors} of {num_documents} documents failed ({ratio:.1%}), "
            f"more than the {max_error_ratio:.1%} accepted"
        )
    return None


def run_items_import(
    file_path: Path,
    num_processes: int,
    config: IndexConfig,
    num_items: int | None = None,
    skip_updates: bool = False,
    partial: bool = False,
    max_error_ratio: float = DEFAULT_MAX_ERROR_RATIO,
):
    """Run a full data import from a JSONL.

    A temporary index is created, and documents are imported into it.
    We then read from the Redis stream containing information about updated
    documents, fetch the full document and index it in Elasticsearch. The
    import is done in parallel using multiple processes. Once the import is
    finished, the alias is updated to point to the new index.

    :param file_path: the path of the JSONL file to import
    :param num_processes: the number of processes to use to perform parallel
        import
    :param config: the index configuration to use
    :param num_items: the number of items to import, defaults to None (all)
    :param skip_updates: if True, skip the updates from Redis
    :param partial: (exclusive with `skip_updates`),
      if True consider we don't have a full import,
      and directly updates items in current index.
    :param max_error_ratio: the share of documents that can fail in a full
      import. Above it, or if no document was indexed, the alias is not moved
      to the new index, so the previous one keeps serving.
    :return: the number of errors encountered
    """
    # we need a large timeout as index creation can take a while because of synonyms
    es_client = connection.get_es_client(request_timeout=600)
    if not partial:
        # we create a temporary index to import to
        # at the end we will change alias to point to it
        index_date = datetime.now().strftime("%Y-%m-%d-%H-%M-%S-%f")
        next_index = f"{config.index.name}-{index_date}"
        index = generate_index_object(next_index, config)
        # create the index, use create method instead of save
        # because it supports additional parameters
        # it can be very long if we have a lot of synonyms to handle
        index.create(using=es_client, timeout="3600s", request_timeout=3600)
        # wait for it to be really available,
        # this can take a lot of time
        # if we have a lot of synonyms
        wait_index_health(es_client, next_index)
    else:
        # use current index
        next_index = config.index.name

    # split the work between processes
    args = []
    for i in range(num_processes):
        args.append(
            (
                config,
                file_path,
                next_index,
                num_items,
                num_processes,
                i,
            )
        )
    # run in parallel
    num_errors = 0
    num_indexed = 0
    error_kinds: collections.Counter[str] = collections.Counter()
    with Pool(num_processes) as pool:
        if num_processes > 1:
            logger.info("Running in parallel with %d processes", num_processes)
            result_iter = iter(pool.starmap(import_parallel, args))
        else:
            # run sequentially, it's easier to debug if we need it
            # we won't use the pool in this case
            logger.info("Running in a single processes")
            result_iter = iter(map(lambda a: import_parallel(*a), args))
        for i, success, errors in result_iter:
            # Note: we log here instead of in sub-process because
            # it's easier to avoid mixing logs, and it works better for pytest
            logger.info("[%d] Indexed %d documents", i, success)
            num_indexed += success
            if errors:
                logger.error(
                    "[%d] Encountered %d errors%s: %s",
                    i,
                    len(errors),
                    (
                        f" (the first {MAX_LOGGED_ERRORS} are shown)"
                        if len(errors) > MAX_LOGGED_ERRORS
                        else ""
                    ),
                    errors[:MAX_LOGGED_ERRORS],
                )
                num_errors += len(errors)
                error_kinds.update(_error_kind(error) for error in errors)
    logger.info(
        "Import of the file: %d documents indexed, %d errors%s",
        num_indexed,
        num_errors,
        (
            ": " + ", ".join(f"{n} x {kind}" for kind, n in error_kinds.most_common())
            if error_kinds
            else ""
        ),
    )
    # update with last index updates (hopefully since the jsonl)
    if not skip_updates:
        num_errors += get_redis_updates(es_client, next_index, config)
    # wait for index refresh
    es_client.indices.refresh(index=next_index)
    if not partial:
        reason = _refuse_new_index(num_indexed, num_errors, max_error_ratio)
        if reason is not None:
            logger.error(
                "The alias %s is NOT moved to the new index %s: %s. "
                "The previous index keeps serving the searches. "
                "Fix the errors and import again, or accept them with "
                "--max-error-ratio. The new index is kept, "
                "`cleanup-indexes` removes the indexes that are not used.",
                config.index.name,
                next_index,
                reason,
            )
            # the caller must see a failure, even if there was no error
            return max(num_errors, 1)
        # make alias point to new index
        update_alias(es_client, next_index, config.index.name)
    if not skip_updates:
        # imported lazily: app.updates imports this module
        from app.updates import reset_checkpoint_after_import

        reset_checkpoint_after_import(es_client, config)
    return num_errors


def perform_taxonomy_import(config: IndexConfig) -> None:
    """Create a new index for taxonomies and import them.

    :param config: the index configuration to use
    """
    es_client = connection.get_es_client()
    # we create a temporary index to import to
    # at the end we will change alias to point to it
    index_date = datetime.now().strftime("%Y-%m-%d-%H-%M-%S-%f")
    next_index = f"{config.taxonomy.index.name}-{index_date}"

    index = generate_taxonomy_index_object(next_index, config)
    # create the index
    index.save()

    import_taxonomies(config, next_index)
    # wait for index refresh
    es_client.indices.refresh(index=next_index)

    # make alias point to new index
    update_alias(es_client, next_index, config.taxonomy.index.name)


def perform_cleanup_indexes(config: IndexConfig) -> int:
    """Delete old indexes (that have no active alias on them)."""
    removed = 0
    # some timeout for it can be long
    es_client = connection.get_es_client(request_timeout=600)
    prefixes = [config.index.name, config.taxonomy.index.name]
    for prefix in prefixes:
        # get all indexes
        indexes = es_client.indices.get_alias(index=f"{prefix}-*")
        # remove all index without alias
        to_remove = [
            index for index, data in indexes.items() if not data.get("aliases")
        ]
        for index in to_remove:
            logger.info("Deleting index %s", index)
            es_client.indices.delete(index=index)
            removed += 1
    return removed


def perform_refresh_synonyms(index_id: str, config: IndexConfig) -> None:
    """Refresh synonyms files generated by taxonomies.

    :param index_id: the id of the index in the configuration
      (not its Elasticsearch name)
    """
    refresh_synonyms(config.index.name, config)
    try:
        check_synonyms_sets_size(config)
    except TooManySynonymsSetsException as e:
        logger.warning(
            cd_(
                """Too many synonyms in some taxonomies: %s
                Consider raising max_synonyms_entries for those taxonomies
                (will require a complete re-index of your data).
                """
            ),
            e,
        )
