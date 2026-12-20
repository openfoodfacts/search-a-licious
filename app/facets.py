"""
A module to help building facets from aggregations
"""

import elastic_transport
import elasticsearch

from . import config
from ._types import (
    FacetInfo,
    FacetItem,
    FacetsFilters,
    FacetsInfos,
    QueryAnalysis,
    SuccessSearchResponse,
)
from .query import RANGE_AGG_SUFFIX
from .query_pipeline import split_field_range
from .taxonomy_es import get_taxonomy_names
from .utils import get_logger

logger = get_logger(__name__)


def get_translations(
    lang: str, items: list[tuple[str, str]], index_config: config.IndexConfig
) -> dict[tuple[str, str], str]:
    """Get translations for a list of items

    The names are a nicety: if they can not be fetched (for example the
    taxonomy index is missing, or Elasticsearch fails on this second query),
    no translation is returned, so that callers keep the ids,
    instead of failing a search that otherwise succeeded.

    :param lang: target language
    :param items: list of (entry id, field_name)
    :param index_config: the index configuration
    :return: a dict mapping (id, field_name) to the translation
    """
    # go from field_name to taxonomy
    field_names = set([field_name for _, field_name in items])
    field_taxonomy: dict[str, str] = {
        # note: the `or ""` is only to make typing understand it can't be None
        field_name: index_config.fields[field_name].taxonomy_name or ""
        for field_name in field_names
        if index_config.fields[field_name].taxonomy_name
    }
    # fetch items names within a single query
    items_to_fetch = [
        (id, field_taxonomy[field_name])
        for id, field_name in items
        if field_name in field_taxonomy
    ]
    if not items_to_fetch:
        return {}
    try:
        items_names = get_taxonomy_names(items_to_fetch, index_config)
    except (elasticsearch.ApiError, elastic_transport.TransportError) as e:
        # log only the type and status: the message may contain request data
        logger.warning(
            "Could not get the names of facet values, keeping their ids: %s (status %s)",
            type(e).__name__,
            getattr(e, "status_code", None),
        )
        return {}
    # compute best translations
    translations: dict[tuple[str, str], str] = {}
    for id, field_name in items:
        item_translation = None
        names = (
            items_names.get((id, field_taxonomy[field_name]))
            if field_name in field_taxonomy
            else None
        )
        if names:
            item_translation = names.get(lang, None)
            # fold back to main language for item
            if not item_translation:
                main_lang = id.split(":", 1)[0]
                item_translation = names.get(main_lang, None)
            # fold back to english
            if not item_translation:
                item_translation = names.get("en", None)
        # eventually translate
        if item_translation:
            translations[(id, field_name)] = item_translation
    return translations


def translate_facets_values(
    lang: str, facets: FacetsInfos, index_config: config.IndexConfig
):
    """Translate values of facets"""
    # harvest items to translate
    items = [
        (item.key, field_name)
        for field_name, info in facets.items()
        for item in info.items
    ]
    translations = get_translations(lang, items, index_config)
    # translate facets
    for field_name, info in facets.items():
        for item in info.items:
            item.name = translations.get((item.key, field_name), item.name)


def build_facets(
    search_result: SuccessSearchResponse,
    query_analysis: QueryAnalysis,
    lang: str,
    index_config: config.IndexConfig,
    facets_names: list[str] | None,
) -> FacetsInfos:
    """Given a search result with aggregations,
    build a list of facets for API response
    """
    aggregations = search_result.aggregations
    facets_filters: FacetsFilters = (
        dict(query_analysis.facets_filters) if query_analysis.facets_filters else {}
    )
    if facets_names is None or aggregations is None:
        return {}
    facets: FacetsInfos = {}
    for field_name in facets_names:
        facet_items: list[FacetItem] = []
        if field_name not in aggregations and field_name not in facets_filters:
            continue
        agg_data = aggregations.get(field_name, {})
        agg_buckets = agg_data.get("buckets", []) if agg_data else []
        selected_values = list(facets_filters.get(field_name, []))
        count_error_margin = agg_data.get("doc_count_error_upper_bound", 0)
        # best values
        facet_items.extend(
            FacetItem(
                # numeric fields return numeric keys
                key=str(bucket["key"]),
                # TECHDEBT(SAL-TECHDEBT-001):
                # compute translated value when facet is taxonomy-backed.
                name=str(bucket["key"]),
                count=bucket["doc_count"],
                selected=str(bucket["key"]) in selected_values,
            )
            for bucket in agg_buckets
        )
        # selected values that are not in aggregations values
        facet_items.extend(
            FacetItem(
                key=value,
                # TECHDEBT(SAL-TECHDEBT-001):
                # compute translated value when facet is taxonomy-backed.
                name=value,
                count=None,  # undefined
                selected=True,
            )
            for value in set(selected_values) - set(item.key for item in facet_items)
        )
        # add other values
        if agg_data["sum_other_doc_count"]:
            facet_items.append(
                FacetItem(
                    key="--other--",
                    # TECHDEBT(SAL-TECHDEBT-002): localize built-in pseudo facet labels.
                    name="Other",
                    count=agg_data["sum_other_doc_count"],
                    selected=False,
                )
            )
        # 2024-06-04: Alex: removed as we don't support it yet
        # at request construction time
        #
        # items_count = sum(item.count or 0 for item in facet_items)
        # and empty values if there are some (taking into account error margin)
        # if (not search_result.is_count_exact) and search_result.count > (
        #     items_count + count_error_margin
        # ):
        #     facet_items.append(
        #         FacetItem(
        #             key="--none--",
        #             # TECHDEBT(SAL-TECHDEBT-002):
        #             # localize built-in pseudo facet labels.
        #             name="None",
        #             # Note:translate_facets_values leave it to user to verify
        #             count=search_result.count - items_count,
        #             # TECHDEBT(SAL-TECHDEBT-003):
        #             #compute selected state for synthetic entries.
        #             selected=False,
        #         )
        #     )
        # re-order to have selected first
        facet_items = [
            item
            for i, item in sorted(
                enumerate(facet_items),
                key=lambda i_item: (not i_item[1].selected, i_item[0]),
            )
        ]
        # bounds of a numeric facet, see create_range_aggregation_clauses
        range_data = aggregations.get(field_name + RANGE_AGG_SUFFIX)
        stats, selected_range = {}, None
        if range_data:
            # a global aggregation wraps the stats when a range is selected
            stats = range_data.get("filtered", {}).get("stats", range_data)
            selected_range, _ = split_field_range(query_analysis.luqum_tree, field_name)
        # append our facet information
        facets[field_name] = FacetInfo(
            # TECHDEBT(SAL-TECHDEBT-004): support translated facet display names.
            name=field_name,
            items=facet_items,
            count_error_margin=count_error_margin,
            min=stats.get("min"),
            max=stats.get("max"),
            selected_min=selected_range[0] if selected_range else None,
            selected_max=selected_range[1] if selected_range else None,
        )
    # translate
    translate_facets_values(lang, facets, index_config)
    return facets
