import re

import elastic_transport
import elasticsearch
import luqum.exceptions
from elasticsearch_dsl import A, Q, Search
from elasticsearch_dsl.aggs import Agg
from luqum.elasticsearch.schema import SchemaAnalyzer
from luqum.elasticsearch.visitor import ElasticsearchQueryBuilder

from ._types import (
    BaseSearchParameters,
    ChartSearchParameters,
    ErrorSearchResponse,
    JSONType,
    PostBaseSearchParameters,
    QueryAnalysis,
    SearchParameters,
    SearchResponse,
    SearchResponseDebug,
    SearchResponseError,
    SuccessSearchResponse,
)
from .config import FieldType, IndexConfig
from .es_query_builder import FullTextQueryBuilder
from .es_scripts import get_script_id
from .exceptions import InvalidLuceneQueryError, UnknownScriptError
from .indexing import generate_index_object
from .postprocessing import BaseResultProcessor
from .query_pipeline import (
    add_languages_suffix,
    boost_phrases,
    check_query,
    compute_facets_filters,
    parse_query,
    resolve_open_ranges,
    resolve_unknown_operation,
)
from .utils import get_logger, str_utils

logger = get_logger(__name__)


def build_elasticsearch_query_builder(config: IndexConfig) -> ElasticsearchQueryBuilder:
    """Create the ElasticsearchQueryBuilder object
    according to our configuration"""
    index = generate_index_object(config.index.name, config)
    options = SchemaAnalyzer(index.to_dict()).query_builder_options()
    # we default to a AND between terms that are just space separated
    options["default_operator"] = ElasticsearchQueryBuilder.MUST
    # remove default_field
    options.pop("default_field", None)
    return FullTextQueryBuilder(**options)


def parse_sort_by_field(sort_by: str | None, config: IndexConfig) -> str | None:
    """Parse `sort_by` parameter, special handling is performed for `text_lang`
    subfield.

    :param sort_by: the raw `sort_by` value
    :param config: the index configuration to use
    :return: None if `sort_by` is not provided or the final value otherwise
    """
    if sort_by is None:
        return None

    operator, sort_by = str_utils.split_sort_by_sign(sort_by)

    for field in config.fields.values():
        if field.name == sort_by:
            if field.type is FieldType.text_lang:
                # use 'main' language subfield for sorting
                sort_by = f"{field.name}.main"
                break

    if operator == "-":
        sort_by = f"-{sort_by}"

    return sort_by


def parse_sort_by_script(
    sort_by: str,
    params: JSONType | None,
    config: IndexConfig,
    index_id: str,
) -> JSONType:
    """Create the ES sort expression to sort by a script"""
    # remove negation mark while retaining we want negative sorting
    operator, sort_by = str_utils.split_sort_by_sign(sort_by)
    script = (config.scripts or {}).get(sort_by)
    if script is None:
        raise UnknownScriptError(f"Unknown script '{sort_by}'")
    script_id = get_script_id(index_id, sort_by)
    # join params and static params
    script_params = dict((params or {}), **(script.static_params or {}))
    return {
        "_script": {
            "type": "number",
            "script": {
                "id": script_id,
                "params": script_params,
            },
            "order": "desc" if operator == "-" else "asc",
        }
    }


def create_aggregation_clauses(
    config: IndexConfig, fields: set[str] | list[str] | None
) -> dict[str, Agg]:
    """Create term bucket aggregation clauses
    for all fields corresponding to facets,
    as defined in the config
    """
    clauses = {}
    if fields is not None:
        for field_name in fields:
            field = config.fields[field_name]
            if field.bucket_agg:
                # TODO - aggregation might depend on agg type or field type
                if field.shard_size is None:
                    clauses[field.name] = A("terms", field=field.name)
                else:
                    clauses[field.name] = A(
                        "terms", field=field.name, shard_size=field.shard_size
                    )
    return clauses


def build_search_query(
    params: BaseSearchParameters,
    es_query_builder: ElasticsearchQueryBuilder,
) -> QueryAnalysis:
    """Build an elasticsearch_dsl Query.

    :param params: SearchParameters containing all search parameters
    :param es_query_builder: the builder to transform
      the luqum tree to an elasticsearch query
    :return: the built Search query
    """
    analysis = parse_query(params.q)
    analysis = compute_facets_filters(analysis)
    analysis = resolve_unknown_operation(analysis)
    analysis = resolve_open_ranges(analysis)
    if params.boost_phrase and params.sort_by is None:
        analysis = boost_phrases(
            analysis,
            params.index_config.match_phrase_boost,
            params.index_config.match_phrase_boost_proximity,
        )
    # add languages for localized fields
    analysis = add_languages_suffix(analysis, params.langs, params.index_config)
    # we are at a goop point to check the query
    check_query(params, analysis)

    logger.debug("luqum query: %s", analysis.luqum_tree)

    return build_es_query(analysis, params, es_query_builder)


def _tiebreak_sort(config: IndexConfig) -> JSONType | None:
    """Last sort key: the id field, which is unique,
    when its type can be sorted on (Elasticsearch cannot sort on a text field).
    """
    field = config.fields.get(config.index.id_field_name)
    is_sortable = field is not None and (
        field.type.is_numeric()
        or field.type in (FieldType.keyword, FieldType.date, FieldType.bool)
    )
    if field is None or not is_sortable:
        return None
    return {field.name: "asc"}


def build_es_query(
    analysis: QueryAnalysis,
    params: BaseSearchParameters,
    es_query_builder: ElasticsearchQueryBuilder,
) -> QueryAnalysis:
    config = params.index_config
    es_query = Search(index=config.index.name)
    # main query
    if analysis.luqum_tree is not None:
        try:
            es_query = es_query.query(
                es_query_builder(analysis.luqum_tree, params.index_config, params.langs)
            )
        except (
            luqum.exceptions.InconsistentQueryException,
            ValueError,
            TypeError,
        ) as e:
            raise InvalidLuceneQueryError(
                "Request could not be transformed by luqum"
            ) from e

    sort_by: JSONType | str | None = None
    if (
        isinstance(params, PostBaseSearchParameters)
        and params.uses_sort_script
        and params.sort_by is not None
    ):
        sort_by = parse_sort_by_script(
            params.sort_by, params.sort_params, config, params.valid_index_id
        )
    else:
        sort_by = parse_sort_by_field(params.sort_by, config)
    tiebreak = _tiebreak_sort(config)
    if tiebreak is not None:
        # results that tie must always come in the same order,
        # or the same product can be on two pages and another on none.
        # Note: a query without any scoring part would be sorted by `_doc`,
        # which Elasticsearch does very fast, sorting on `_score` is slower.
        es_query = es_query.sort(sort_by if sort_by is not None else "_score", tiebreak)
    elif sort_by is not None:
        es_query = es_query.sort(sort_by)

    if isinstance(params, ChartSearchParameters):
        # keep results that can be plotted on at least one chart
        es_query = es_query.filter(
            "bool",
            should=[
                Q("bool", filter=[Q("exists", field=c.x), Q("exists", field=c.y)])
                for c in params.charts
            ],
            minimum_should_match=1,
        )
        fields = sorted(
            {f for c in params.charts for f in (c.x, c.y)}
            # the result processor may need the id to compute a requested field
            | ({config.index.id_field_name, *params.fields} if params.fields else set())
        )
        es_query = es_query.source(fields).extra(size=params.max_entries, from_=0)
    elif isinstance(params, SearchParameters):
        agg_fields = set(params.facets) if params.facets is not None else set()
        if params.charts is not None:
            agg_fields.update(
                [
                    chart.field
                    for chart in params.charts
                    if chart.chart_type == "DistributionChart"
                ]
            )
        for agg_name, agg in create_aggregation_clauses(config, agg_fields).items():
            es_query.aggs.bucket(agg_name, agg)
        es_query = es_query.extra(
            size=params.page_size,
            from_=params.page_size * (params.page - 1),
        )
    return analysis.clone(es_query=es_query)


def build_completion_query(
    q: str,
    taxonomy_names: list[str],
    langs: list[str],
    size: int,
    config: IndexConfig,
    fuzziness: int | None = 2,
):
    """Build an elasticsearch_dsl completion Query.

    :param q: the user autocomplete query
    :param taxonomy_names: a list of taxonomies we want to search in
    :param langs: the languages we want search in
    :param size: number of results to return
    :param config: the index configuration to use
    :param fuzziness: fuzziness parameter for completion query
    :return: the built Query
    """
    query = Search(index=config.taxonomy.index.name)
    for lang in langs:
        completion_clause = {
            "field": f"synonyms.{lang}",
            "size": size,
            "contexts": {"taxonomy_name": taxonomy_names},
            "skip_duplicates": True,
        }
        if fuzziness is not None:
            completion_clause["fuzzy"] = {"fuzziness": fuzziness}

        query = query.suggest(
            f"taxonomy_suggest_{lang}",
            q,
            completion=completion_clause,
        )
    # limit returned fields
    # (`source` returns a new query, it does not change this one)
    query = query.source(fields=["id", "taxonomy_name", "name"])
    return query


# Elasticsearch refuses a regular expression longer than 1000 characters,
# and no taxonomy entry is worth searching with such a long input
MAX_CONTAINS_QUERY_LENGTH = 250


def _escape_regexp(value: str) -> str:
    """Escape the characters having a meaning in an Elasticsearch regexp

    The input is normalized before, which already turns all of them into `-`.
    This is a safety net, in case the normalization changes."""
    return re.sub(r'([.?+*|{}\[\]()"\\])', r"\\\1", value)


def contains_patterns(query_id: str) -> dict[str_utils.MatchType, str]:
    """The regular expressions matching a synonym, for each kind of match

    An Elasticsearch regexp must match the whole value.

    :param query_id: the normalized input of the user
    :return: the regexp of each kind of match
    """
    escaped = _escape_regexp(query_id)
    patterns = {
        str_utils.MatchType.START: f"{escaped}.*",
        str_utils.MatchType.INSIDE: f".*{escaped}.*",
    }
    words = query_id.split("-")
    # with a single word, it is the same as "inside"
    if len(words) > 1:
        in_order = ".*".join(_escape_regexp(word) for word in words)
        patterns[str_utils.MatchType.WORDS] = f".*{in_order}.*"
    return patterns


def build_contains_completion_query(
    q: str,
    taxonomy_names: list[str],
    langs: list[str],
    size: int,
    config: IndexConfig,
):
    """Build the query of an autocomplete matching inside the synonyms

    This matches like the suggestions of Product Opener: first the entries with
    a synonym starting with the input, then those containing it, then those
    containing its words in order.

    :param q: the user autocomplete query
    :param taxonomy_names: a list of taxonomies we want to search in
    :param langs: the languages we want search in, the first one is used to
        sort the entries by name
    :param size: number of results to return
    :param config: the index configuration to use
    :return: the built Query
    """
    clauses = []
    for lang in langs:
        query_id = str_utils.normalize_for_matching(q, lang)
        if not query_id or len(query_id) > MAX_CONTAINS_QUERY_LENGTH:
            continue
        for match_type, pattern in contains_patterns(query_id).items():
            regexp = {"value": pattern, "flags": "NONE"}
            clauses.append(
                Q(
                    "constant_score",
                    filter=Q("regexp", **{f"synonyms_normalized.{lang}": regexp}),
                    boost=int(match_type),
                )
            )
    # the score is the one of the best match, whatever the language
    match = Q("dis_max", queries=clauses) if clauses else Q("match_none")
    return (
        Search(index=config.taxonomy.index.name)
        .query(
            Q("bool", must=[match], filter=[Q("terms", taxonomy_name=taxonomy_names)])
        )
        .sort(
            "_score",
            {
                f"name.{langs[0]}": {
                    "order": "asc",
                    "missing": "_last",
                    "unmapped_type": "keyword",
                }
            },
            "id",
            "taxonomy_name",
        )
        .source(
            ["id", "taxonomy_name", "name", *(f"synonyms.{lang}" for lang in langs)]
        )
        .extra(size=min(max(size, 0), 10_000))
    )


def execute_query(
    query: Search,
    result_processor: BaseResultProcessor,
    page: int,
    page_size: int,
    projection: set[str] | None = None,
) -> SearchResponse:
    errors = []
    debug = SearchResponseDebug(es_query=query.to_dict())
    try:
        results = query.execute()
    except elasticsearch.BadRequestError as e:
        logger.warning(
            "Client query error from Elasticsearch: %s %s", str(e), str(e.body)
        )
        errors.append(
            SearchResponseError(
                title="InvalidLuceneQueryError",
                description=str(e),
                status=400,
            )
        )
        return ErrorSearchResponse(debug=debug, errors=errors)
    except elasticsearch.ApiError as e:
        logger.error("Error while running query: %s %s", str(e), str(e.body))
        error_status = 400 if getattr(e, "status_code", None) == 400 else None
        errors.append(
            SearchResponseError(
                title="es_api_error",
                description=str(e),
                status=error_status,
            )
        )
        return ErrorSearchResponse(debug=debug, errors=errors)
    except (
        elastic_transport.ConnectionError,
        elastic_transport.ConnectionTimeout,
    ) as e:
        # a timeout is not a ConnectionError for the Elasticsearch client
        errors.append(
            SearchResponseError(title="es_connection_error", description=str(e))
        )
        return ErrorSearchResponse(debug=debug, errors=errors)

    response = result_processor.process(results, projection)
    count = response["count"]
    return SuccessSearchResponse(
        page=page,
        page_size=page_size,
        page_count=count // page_size + int(bool(count % page_size)),
        debug=debug,
        **response,
    )
