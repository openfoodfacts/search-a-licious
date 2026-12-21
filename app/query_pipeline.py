from typing import TypeGuard

import luqum.exceptions
from luqum import tree
from luqum.thread import parse as thread_safe_parse
from luqum.utils import OpenRangeTransformer, UnknownOperationResolver

from ._types import BaseSearchParameters, QueryAnalysis
from .config import IndexConfig
from .exceptions import InvalidLuceneQueryError, QueryCheckError
from .query_transformers import (
    LanguageSuffixTransformer,
    PhraseBoostTransformer,
    QueryCheck,
)


def parse_query(q: str | None) -> QueryAnalysis:
    """Begin query analysis by parsing the query."""
    analysis = QueryAnalysis(text_query=q)
    if q is None or not q.strip():
        return analysis
    try:
        # the shared PLY parser is not thread-safe, use the per-thread one
        analysis.luqum_tree = thread_safe_parse(q)
        # TECHDEBT(SAL-TECHDEBT-006): align parser UnknownFilter handling with
        # the UnknownOperation resolution strategy.
    except (
        luqum.exceptions.ParseError,
        luqum.exceptions.InconsistentQueryException,
        ValueError,
        TypeError,
    ) as e:
        raise InvalidLuceneQueryError("Request could not be analyzed by luqum") from e
    return analysis


def compute_facets_filters(q: QueryAnalysis) -> QueryAnalysis:
    """Extract facets filters from the query

    For now it only handles SearchField under a top AND operation,
    which expression is a bare term or a OR operation of bare terms.

    We do not verify if the field is an aggregation field or not,
    that can be done at a later stage

    :return: a new QueryAnalysis with facets_filters attribute
       as a dictionary of field names and list of values to filter on
    """
    if q.luqum_tree is None:
        return q

    filters = {}

    def _process_search_field(expr, field_name):
        facet_filter = None
        if isinstance(expr, tree.Term):
            # simple term
            facet_filter = [str(expr)]
        elif isinstance(expr, tree.FieldGroup):
            # use recursion
            _process_search_field(expr.expr, field_name)
        elif isinstance(expr, tree.OrOperation) and all(
            isinstance(item, tree.Term) for item in expr.children
        ):
            # OR operation of simple terms
            facet_filter = [str(item) for item in expr.children]
        if facet_filter:
            if field_name not in filters:
                filters[field_name] = facet_filter
            else:
                # avoid the case of double expression, we don't handle it
                filters.pop(field_name)

    if isinstance(q.luqum_tree, (tree.AndOperation, tree.UnknownOperation)):
        for child in q.luqum_tree.children:
            if isinstance(child, tree.SearchField):
                _process_search_field(child.expr, child.name)
    # case of a single search field
    elif isinstance(q.luqum_tree, tree.SearchField):
        _process_search_field(q.luqum_tree.expr, q.luqum_tree.name)
    # remove quotes around values
    filters = {
        field_name: [value.strip('"') for value in values]
        for field_name, values in filters.items()
    }
    return q.clone(facets_filters=filters)


def split_field_range(
    luqum_tree: tree.Item | None, field_name: str
) -> tuple[tuple[str, str] | None, tree.Item | None]:
    """Find the range on a field that filters the whole query, for range facets

    Like compute_facets_filters, only a top AND operation is looked at.
    Only an inclusive range, like `field:[1 TO 3]`, is found:
    not `field:{1 TO 3}`, `field:>1` or `field:([1 TO 3])`.
    `field:>=1` and `field:<=3` are found once resolve_open_ranges
    has turned them into `field:[1 TO *]` and `field:[* TO 3]`.
    The query is not changed.

    :return: the (low, high) bounds of the range, or None if there is none,
      and the query without this range (None if nothing is left)
    """

    def is_field_range(item) -> TypeGuard[tree.SearchField]:
        return (
            isinstance(item, tree.SearchField)
            and item.name == field_name
            and isinstance(item.expr, tree.Range)
            # a slider selection includes its bounds
            and item.expr.include_low
            and item.expr.include_high
        )

    operation = (
        luqum_tree
        if isinstance(luqum_tree, (tree.AndOperation, tree.UnknownOperation))
        else None
    )
    children = list(operation.children) if operation else [luqum_tree]
    ranges = [child for child in children if is_field_range(child)]
    if len(ranges) != 1:
        return None, luqum_tree
    found = ranges[0]
    rest = [child for child in children if child is not found]
    # a negative bound, parsed as a negation, keeps the space before "TO"
    bounds = (str(found.expr.low).strip(), str(found.expr.high).strip())
    if operation is not None and len(rest) > 1:
        return bounds, type(operation)(*rest)
    return bounds, rest[0] if rest else None


def add_languages_suffix(
    analysis: QueryAnalysis, langs: list[str], config: IndexConfig
) -> QueryAnalysis:
    """Add correct languages suffixes to fields of type text_lang or taxonomy

    This match in a langage OR another
    """
    if analysis.luqum_tree is None:
        return analysis
    # unsupported languages would produce sub-fields that do not exist
    supported_langs = [lang for lang in langs if lang in config.supported_langs_set]
    if not supported_langs:
        # nothing to suffix with, keep the query as is rather than failing it
        return analysis
    transformer = LanguageSuffixTransformer(
        lang_fields=set(config.lang_fields), langs=supported_langs
    )
    analysis.luqum_tree = transformer.visit(analysis.luqum_tree)
    return analysis


def resolve_unknown_operation(analysis: QueryAnalysis) -> QueryAnalysis:
    """Resolve unknown operations in the query to a AND"""
    if analysis.luqum_tree is None:
        return analysis
    transformer = UnknownOperationResolver(resolve_to=tree.AndOperation)
    analysis.luqum_tree = transformer.visit(analysis.luqum_tree)
    return analysis


def boost_phrases(
    analysis: QueryAnalysis, boost: float, proximity: int | None
) -> QueryAnalysis:
    """Boost all phrases in the query"""
    if analysis.luqum_tree is None:
        return analysis
    transformer = PhraseBoostTransformer(boost=boost, proximity=proximity)
    analysis.luqum_tree = transformer.visit(analysis.luqum_tree)
    return analysis


def check_query(params: BaseSearchParameters, analysis: QueryAnalysis) -> None:
    """Run some sanity checks on the luqum query"""
    if analysis.luqum_tree is None:
        return
    checker = QueryCheck(index_config=params.index_config, zeal=1)
    errors = checker.errors(analysis.luqum_tree)
    if errors:
        raise QueryCheckError("Found errors while checking query", errors=errors)


def resolve_open_ranges(analysis: QueryAnalysis) -> QueryAnalysis:
    """We need to resolve open ranges to closed ranges
    before using elasticsearch query builder"""
    if analysis.luqum_tree is None:
        return analysis
    transformer = OpenRangeTransformer()
    analysis.luqum_tree = transformer.visit(analysis.luqum_tree)
    return analysis
