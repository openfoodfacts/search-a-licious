import pytest
from luqum.parser import parser

from app.query_pipeline import split_field_range


def _text(luqum_tree):
    """The query as text, with spaces normalized"""
    return None if luqum_tree is None else " ".join(str(luqum_tree).split())


@pytest.mark.parametrize(
    "query,selected,rest",
    [
        # the range is taken out, the rest of the query is kept
        ("chocolate additives_n:[1 TO 3]", ("1", "3"), "chocolate"),
        ("chocolate AND additives_n:[1 TO 3]", ("1", "3"), "chocolate"),
        ("bio chocolate additives_n:[1 TO 3]", ("1", "3"), "bio chocolate"),
        # nothing left: the bounds are computed on all the documents
        ("additives_n:[1 TO 3]", ("1", "3"), None),
        # an open end stays "*"
        ("additives_n:[1 TO *]", ("1", "*"), None),
        # bounds are kept as written
        ("additives_n:[-5 TO -1]", ("-5", "-1"), None),
        ("additives_n:[0.5 TO 0.75]", ("0.5", "0.75"), None),
        ("additives_n:[3 TO 1]", ("3", "1"), None),
        # no range of this field: the query is not changed
        ("chocolate", None, "chocolate"),
        ("chocolate sugar:[1 TO 3]", None, "chocolate sugar:[1 TO 3]"),
        ("additives_n:3", None, "additives_n:3"),
        # a range that is not a filter of the whole query is not a selection
        (
            "chocolate OR additives_n:[1 TO 3]",
            None,
            "chocolate OR additives_n:[1 TO 3]",
        ),
        # two ranges on the same field are not a slider selection
        (
            "additives_n:[1 TO 3] additives_n:[2 TO 4]",
            None,
            "additives_n:[1 TO 3] additives_n:[2 TO 4]",
        ),
    ],
)
def test_split_field_range(query, selected, rest):
    found, remaining = split_field_range(parser.parse(query), "additives_n")
    assert found == selected
    assert _text(remaining) == rest


def test_split_field_range_does_not_change_the_query():
    luqum_tree = parser.parse("chocolate additives_n:[1 TO 3]")
    split_field_range(luqum_tree, "additives_n")
    # the search itself must still use the range
    assert _text(luqum_tree) == "chocolate additives_n:[1 TO 3]"


@pytest.mark.parametrize(
    "query",
    [
        # excluded bounds can't be shown as a slider selection, which includes them
        "additives_n:{1 TO 3}",
        "additives_n:[1 TO 3}",
        "additives_n:{1 TO 3]",
        # only a plain range at the top of the query is a selection
        "additives_n:([1 TO 3])",
        "(chocolate additives_n:[1 TO 3])",
        "additives_n:>1",
        # before resolve_open_ranges, see test_range_facet_bounds_with_comparison
        "additives_n:<=3",
    ],
)
def test_split_field_range_unsupported_formats(query):
    luqum_tree = parser.parse(query)
    found, remaining = split_field_range(luqum_tree, "additives_n")
    assert found is None
    assert remaining is luqum_tree
