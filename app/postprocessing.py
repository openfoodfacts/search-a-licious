from functools import lru_cache

from elasticsearch_dsl.response import Response

from app._types import JSONType
from app.config import IndexConfig
from app.utils import load_class_object_from_string


@lru_cache(maxsize=128)
def _prepare_projection(
    fields: frozenset[str],
) -> tuple[frozenset[str], dict[str, frozenset[str]]]:
    # Each recursive projection uses the remaining suffixes as its cached key.
    roots = set()
    subfields_by_name: dict[str, set[str]] = {}
    for field in fields:
        name, separator, subfield = field.partition(".")
        roots.add(name)
        if separator:
            subfields_by_name.setdefault(name, set()).add(subfield)
    return frozenset(roots), {
        name: frozenset(subfields) for name, subfields in subfields_by_name.items()
    }


def _project_fields(
    result: JSONType,
    fields: set[str] | frozenset[str],
) -> JSONType:
    """Select fields recursively through objects and arrays of objects."""
    _, subfields_by_name = _prepare_projection(frozenset(fields))
    projected = {}
    for name, value in result.items():
        if name in fields:
            projected[name] = value
        elif isinstance(value, (dict, list)):
            subfields = subfields_by_name.get(name)
            if subfields:
                if isinstance(value, list):
                    projected[name] = _project_list(value, subfields)
                else:
                    selected = _project_fields(value, subfields)
                    if selected:
                        projected[name] = selected
    return projected


def _project_list(values: list, fields: frozenset[str]) -> list:
    return [
        (
            _project_fields(value, fields)
            if isinstance(value, dict)
            else _project_list(value, fields)
        )
        for value in values
        if isinstance(value, (dict, list))
    ]


class BaseResultProcessor:
    def __init__(self, config: IndexConfig) -> None:
        self.config = config

    def process(self, response: Response, projection: set[str] | None) -> JSONType:
        """Post process results to add some information,
        or transform results to flatten them
        """
        output = {
            "took": response.took,
            "timed_out": response.timed_out,
            "count": response.hits.total["value"],
            "is_count_exact": response.hits.total["relation"] == "eq",
        }
        hits = []
        for hit in response.hits:
            result = self.process_result(hit.to_dict(), projection)
            result["_score"] = hit.meta.score
            hits.append(result)
        output["hits"] = hits
        output["aggregations"] = response.aggregations.to_dict()
        return output

    def process_result(self, result: JSONType, projection: set[str] | None) -> JSONType:
        """Process a single result"""
        # TODO make it an unsplit option or move to specific off post processing
        for fname in self.config.text_lang_fields:
            if fname not in result:
                continue
            # Flatten the language dict
            lang_values = result.pop(fname)
            for lang, text in lang_values.items():
                # FIXME: this reproduces OFF behaviour, but is this a good thing?
                suffix = "" if lang == "main" else f"_{lang}"
                result[f"{fname}{suffix}"] = text
        # personalize the result
        processing_fields = (
            set(_prepare_projection(frozenset(projection))[0])
            if projection
            else projection
        )
        result = self.process_after(result, processing_fields)
        if projection:
            result = _project_fields(result, projection)
        return result

    def process_after(
        self, result: JSONType, projection: set[str] | None = None
    ) -> JSONType:
        """Subclass this method to post-process documents.

        ``projection`` contains root field names, not dotted paths: a request
        for ``nutriments.sugars_100g`` passes ``{"nutriments"}``. The full field
        selection is applied after this hook returns. None or an empty set
        means all fields were requested.
        """
        return result


def load_result_processor(config: IndexConfig) -> BaseResultProcessor | None:
    """Load the result processor class from the config.

    :param config: the index configuration to use
    :return: the initialized result processor
    """
    result_processor_cls = (
        load_class_object_from_string(config.result_processor)
        if config.result_processor is not None
        else BaseResultProcessor
    )
    return result_processor_cls(config)


def process_taxonomy_completion_response(
    response: Response, input: str, langs: list[str], size: int | None = None
) -> JSONType:
    """Build the answer of the autocomplete from the response of Elasticsearch

    There is a suggester per language, each one returning up to `size`
    options: they are merged, and the `size` best ones are kept.

    :param response: the response of Elasticsearch
    :param input: the text the user typed
    :param langs: the languages asked, the first one gives the name
    :param size: the maximum number of options to return, no limit by default
    """
    output = {"took": response.took, "timed_out": response.timed_out}
    options = []
    # the same entry is found by the suggesters of several languages,
    # but an id is not unique across taxonomies
    seen = set()
    exact_matches = set()
    query = input.casefold()
    lang = langs[0]
    for suggestion_id in dir(response.suggest):
        if not suggestion_id.startswith("taxonomy_suggest_"):
            continue
        for suggestion in getattr(response.suggest, suggestion_id):
            for option in suggestion.options:
                entry = (option._source["id"], option._source["taxonomy_name"])
                # A later language can match exactly even if we already kept this entry.
                if option.text.casefold() == query:
                    exact_matches.add(entry)
                if entry in seen:
                    continue
                seen.add(entry)
                result = {
                    "id": option._source["id"],
                    "text": option.text,
                    "name": getattr(option._source["name"], lang, ""),
                    "score": option._score,
                    "input": input,
                    "taxonomy_name": option._source["taxonomy_name"],
                }
                options.append(result)
    options.sort(
        key=lambda option: (
            (option["id"], option["taxonomy_name"]) in exact_matches,
            option["score"],
        ),
        reverse=True,
    )
    output["options"] = options if size is None else options[:size]
    return output
