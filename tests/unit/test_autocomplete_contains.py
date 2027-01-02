"""Tests of the autocomplete matching inside the synonyms (`match=contains`)."""

import re
import types
from unittest import mock
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app._import import gen_taxonomy_documents
from app.api import app
from app.config import IndexConfig
from app.query import build_contains_completion_query, contains_patterns
from app.taxonomy import Taxonomy, TaxonomyNode
from app.utils.str_utils import MatchType, match_type, normalize_for_matching


@pytest.mark.parametrize(
    "text, lang, expected",
    [
        ("Chocolate Biscuits", "en", "chocolate-biscuits"),
        # accents are removed for some languages only, as in Product Opener
        ("Crème  dessert café", "fr", "creme-dessert-cafe"),
        ("Crème", "de", "crème"),
        ("Œufs de caille", "fr", "oeufs-de-caille"),
        # the same accented letter, written with a combining character
        ("Café", "fr", "cafe"),
        ("Häagen-Dazs", "xx", "haagen-dazs"),
        # punctuation separates words
        ("EU/non-EU Agriculture", "en", "eu-non-eu-agriculture"),
        (" 100% &quot;bio&quot;, E.U. ", "en", "100-bio-e-u"),
        ("l’huile d'olive", "fr", "l-huile-d-olive"),
        # other scripts are kept
        ("牛奶 巧克力", "zh", "牛奶-巧克力"),
        (" !?* ", "en", ""),
    ],
)
def test_normalize_for_matching(text, lang, expected):
    assert normalize_for_matching(text, lang) == expected


@pytest.mark.parametrize(
    "query_id, synonym_id, expected",
    [
        ("choc", "chocolate-biscuits", MatchType.START),
        ("bis", "chocolate-biscuits", MatchType.INSIDE),
        ("late-bis", "chocolate-biscuits", MatchType.INSIDE),
        ("choc-bis", "chocolate-biscuits", MatchType.WORDS),
        ("bis-choc", "chocolate-biscuits", MatchType.NONE),
        # a word can not be used twice
        ("bis-bis", "chocolate-biscuits", MatchType.NONE),
        ("tea", "chocolate-biscuits", MatchType.NONE),
        ("", "chocolate-biscuits", MatchType.NONE),
    ],
)
def test_match_type(query_id, synonym_id, expected):
    assert match_type(synonym_id, query_id) == expected


def test_patterns_find_the_same_synonyms_as_match_type():
    """The regexps sent to Elasticsearch and the Python matching must agree"""
    synonyms = ["chocolate-biscuits", "biscuits-and-cakes", "bis", "cake-bis", "x"]
    queries = ["bis", "choc-bis", "bis-cak", "cakes", "s-and", "a-a", "x"]
    for query_id in queries:
        patterns = contains_patterns(query_id)
        for synonym_id in synonyms:
            matched = [
                found
                for found, pattern in patterns.items()
                if re.fullmatch(pattern, synonym_id)
            ]
            assert max(matched, default=MatchType.NONE) == match_type(
                synonym_id, query_id
            ), (query_id, synonym_id)


def test_query_only_contains_safe_regexps(default_config: IndexConfig):
    """The special characters of what the user typed do not reach the regexp"""
    query = build_contains_completion_query(
        'a.*b?+|{}[]()"\\#@&<>~c', ["categories"], ["en"], 10, default_config
    ).to_dict()
    clauses = query["query"]["bool"]["must"][0]["dis_max"]["queries"]
    assert [
        clause["constant_score"]["filter"]["regexp"]["synonyms_normalized.en"]["value"]
        for clause in clauses
    ] == ["a-b-c.*", ".*a-b-c.*", ".*a.*b.*c.*"]


@pytest.mark.parametrize("q", ["!!!", "a" * 300])
def test_query_without_usable_input_matches_nothing(default_config: IndexConfig, q):
    query = build_contains_completion_query(
        q, ["categories"], ["en"], 10, default_config
    ).to_dict()
    assert query["query"]["bool"]["must"] == [{"match_none": {}}]


def test_taxonomy_documents_have_normalized_synonyms(default_config: IndexConfig):
    taxonomy = Taxonomy("categories")
    taxonomy.nodes["en:milk"] = TaxonomyNode(
        id="en:milk",
        names={"fr": "Lait écrémé"},
        synonyms={"fr": ["lait ecreme", "Lait-écrémé", "!!"]},
    )
    default_config.taxonomy.preprocessor = None
    with patch("app._import.iter_taxonomies", return_value=[taxonomy]):
        documents = list(gen_taxonomy_documents(default_config, "next-index", {"fr"}))

    # without empty nor repeated values
    assert documents[0]["_source"]["synonyms_normalized"] == {"fr": ["lait-ecreme"]}


class _Hit:
    def __init__(self, score: float, source: dict):
        self.meta = types.SimpleNamespace(score=score)
        self._source = source

    def to_dict(self):
        return self._source


def test_autocomplete_contains_gives_the_matched_synonym(default_config):
    hit = _Hit(
        1.0,
        {
            "id": "en:chocolate-biscuits",
            "taxonomy_name": "categories",
            "name": {"fr": "Biscuits au chocolat"},
            "synonyms": {
                "en": {"input": ["Chocolate biscuits"]},
                "fr": {"input": ["Biscuits au chocolat", "Choco biscuit"]},
            },
        },
    )
    response = types.SimpleNamespace(took=2, timed_out=False, hits=[hit])
    with mock.patch("app.api.build_contains_completion_query") as build:
        build.return_value.execute.return_value = response
        build.return_value.to_dict.return_value = {}
        result = TestClient(app).get(
            "/autocomplete",
            params={
                "q": "oco bis",
                "taxonomy_names": "categories",
                "langs": "fr,en",
                "match": "contains",
            },
        )

    assert result.status_code == 200
    assert result.json()["options"] == [
        {
            "id": "en:chocolate-biscuits",
            # "Biscuits au chocolat" does not contain the words in this order
            "text": "Choco biscuit",
            "name": "Biscuits au chocolat",
            "score": 1.0,
            "input": "oco bis",
            "taxonomy_name": "categories",
        }
    ]


@pytest.mark.parametrize(
    "params",
    [
        {"match": "contains", "fuzziness": 1},
        {"match": "regexp"},
    ],
)
def test_autocomplete_refuses_invalid_matching(default_config, params):
    result = TestClient(app).get(
        "/autocomplete",
        params={"q": "choc", "taxonomy_names": "categories", **params},
    )
    assert result.status_code == 422
