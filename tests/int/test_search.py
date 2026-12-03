from typing import Any, Literal

import pytest
from fastapi import Response

from .data_generation import Product


def search_sample():
    # category granulated sugars has synonyms white sugars / refined sugars
    # and in french saccharose, saccarose, sucre blanc, suche de table
    # label organic has synonyms organically grown / organically produced
    # / from organic farming
    # and french bio / biologique / issu de l'agriculture biologique

    # some brown sugar nutrients
    brown_sugar_nutriments = dict(
        nutriments__energy_kcal_100g=350,
        nutriments__carbohydrates_100g=90,
        nutriments__sugars_100g=90,
        nutriments__proteins_100g=1.5,
    )
    data = [
        # some sugar
        Product(
            code="3012345670001",
            product_name_en="Main Granulated Sugar",
            product_name_fr="Sucre semoule principal",
            categories_tags=["en:sweeteners", "en:sugars", "en:granulated-sugars"],
            labels_tags=["en:no-lactose", "en:organic"],
        ),
        Product(
            code="3012345670002",
            product_name_en="Organic Granulated Sugar",
            product_name_fr="Sucre semoule bio",
            categories_tags=["en:sweeteners", "en:sugars", "en:granulated-sugars"],
            labels_tags=["en:organic"],
        ),
        Product(
            code="3012345670003",
            product_name_en="No Lactose Granulated Sugar",
            product_name_fr=None,
            categories_tags=["en:sweeteners", "en:sugars", "en:granulated-sugars"],
            labels_tags=["en:no-lactose"],
        ),
        Product(
            code="3012345670004",
            product_name_en="No label Granulated Sugar",
            product_name_fr=None,
            categories_tags=["en:sweeteners", "en:sugars", "en:granulated-sugars"],
            labels_tags=None,
        ),
        Product(
            code="3012345670005",
            product_name_en="Organic Brown Sugar",
            product_name_fr="Sucre roux bio",
            categories_tags=["en:sweeteners", "en:sugars", "en:brown-sugars"],
            labels_tags=["en:organic"],
            **brown_sugar_nutriments,
        ),
        Product(
            code="3012345670006",
            product_name_en="Brown Sugar",
            product_name_fr="Sucre roux",
            categories_tags=["en:sweeteners", "en:sugars", "en:brown-sugars"],
            labels_tags=[],
            **brown_sugar_nutriments,
        ),
    ]
    # make created_t, modified_t and unique_scans_n predictable for sorting
    created_t = 1537090000
    modified_t = 1700525044
    day_in_second = 86400
    for i, product in enumerate(data):
        product["created_t"] = created_t - i * day_in_second
        product["last_modified_t"] = modified_t + i * day_in_second
        product["unique_scans_n"] = (i + 1) * 100
    return data


@pytest.fixture
def sample_data(data_ingester):
    data = search_sample()
    data_ingester(data)
    yield data


def hits_attr(data, name):
    """small utility to list attrs"""
    return [product[name] for product in data["hits"]]


def list_of_dict_to_comparable(list_of_dicts) -> set[tuple[tuple[Any]]]:
    """We want to compare lists of dict without taking order into account,
    but they are not hashable

    transform to set of tuples of tuples
    """
    return set(tuple(sorted(dict_.items())) for dict_ in list_of_dicts)


GetType = Literal["GET"]
PostType = Literal["POST"]
GetOrPostType = GetType | PostType
GET_POST: list[GetOrPostType] = ["GET", "POST"]


def do_search(
    test_client,
    req_type: GetOrPostType,
    params: dict[str, Any],
    code=200,
    path="/search",
) -> tuple[Response, dict[str, Any]]:
    if req_type == "GET":
        # eventually transform list[str] to str
        for field in ("langs", "fields", "debug_info", "facets", "charts"):
            if isinstance(params.get(field), list):
                params[field] = ",".join(params[field])
        if params.get("boost_phrase"):
            params["boost_phrase"] = "1"
        resp = test_client.get(path, params=params)
    else:
        resp = test_client.post(path, json=params)
    assert resp.status_code == code
    return resp, resp.json()


@pytest.mark.parametrize("req_type", GET_POST)
def test_search_all(req_type, sample_data, test_client):
    _, data = do_search(test_client, req_type, {"sort_by": "unique_scans_n"})
    # all products
    assert data["count"] == 6
    assert len(data["hits"]) == 6
    # no duplicates
    assert len(set(hits_attr(data, "code"))) == 6
    # sorted ok
    assert hits_attr(data, "unique_scans_n") == list(range(100, 700, 100))


@pytest.mark.parametrize("req_type", GET_POST)
def test_search_sort_by_created_t(req_type, sample_data, test_client):
    _, data = do_search(test_client, req_type, {"sort_by": "created_t"})
    # all products
    assert data["count"] == 6
    assert len(data["hits"]) == 6
    # no duplicates
    assert len(set(hits_attr(data, "code"))) == 6
    # sorted ok
    created_t = hits_attr(data, "created_t")
    assert sorted(created_t) == created_t

    # reverse sort
    _, data = do_search(test_client, req_type, {"sort_by": "-created_t"})
    # all products
    assert data["count"] == 6
    # sorted ok
    created_t = hits_attr(data, "created_t")
    assert sorted(created_t) == list(reversed(created_t))


@pytest.mark.parametrize("req_type", GET_POST)
@pytest.mark.parametrize("sort_by", [None, "nova_groups", "-nova_groups"])
def test_pages_of_tied_results_do_not_overlap(
    req_type, sort_by, data_ingester, test_client
):
    """Every product ties (same score, same sort value): a fixed order is needed,
    or a product can be on two pages and another on none"""
    products = [Product(code=f"30123459{i:04d}", unique_scans_n=15) for i in range(25)]
    # indexed in the reverse order of the codes: without a tie-break, ties come
    # in indexing order
    data_ingester(list(reversed(products)))
    params = {"q": "", "page_size": 7, "fields": ["code"]}
    if sort_by:
        params["sort_by"] = sort_by
    codes = []
    for page in range(1, 5):
        _, data = do_search(test_client, req_type, {**params, "page": page})
        codes += hits_attr(data, "code")
    assert len(codes) == 25
    assert sorted(codes) == sorted(p["code"] for p in products)
    # ties are ordered by code
    assert codes == sorted(codes)


@pytest.mark.parametrize("req_type", GET_POST)
def test_relevance_score_is_still_returned(req_type, sample_data, test_client):
    _, data = do_search(test_client, req_type, {"q": "sugar", "fields": ["code"]})
    scores = [hit["_score"] for hit in data["hits"]]
    assert scores and all(isinstance(score, float) and score > 0 for score in scores)
    # best match first
    assert scores == sorted(scores, reverse=True)


ALL_CODES = [s["code"] for s in search_sample()]
ORGANIC_CODES = ["3012345670001", "3012345670002", "3012345670005"]
NO_LACTOSE_CODES = ["3012345670001", "3012345670003"]
BROWN_SUGAR_CODES = ["3012345670005", "3012345670006"]


def xfail_param(*args):
    return pytest.param(*args, marks=pytest.mark.xfail)


@pytest.mark.parametrize("req_type", GET_POST)
@pytest.mark.parametrize(
    "req,codes",
    [
        # empty string query is not a problem
        ({"q": "", "sort_by": "created_t"}, ALL_CODES),
        # simple queries
        ({"q": "sugar"}, ALL_CODES),
        ({"q": "brown"}, ["3012345670005", "3012345670006"]),
        # fuzzy search
        ({"q": "sugr~1"}, ALL_CODES),
        # this also searches in labels
        ({"q": "organic"}, ORGANIC_CODES),
        # synonym of label organic, will work only if we boost phrase
        ({"q": "organically grown", "boost_phrase": True}, ORGANIC_CODES),
        # also works for translations
        ({"q": "bio", "langs": ["fr"]}, ORGANIC_CODES),
        ({"q": "bio", "langs": ["en,fr"]}, ORGANIC_CODES),
        # with more terms this does not work, yet, see
        xfail_param(
            {"q": "organically grown plants", "boost_phrase": True}, ORGANIC_CODES
        ),
        # as phrase
        ({"q": '"organically grown"'}, ORGANIC_CODES),
        (
            {"q": '"issu de l\'agriculture biologique"', "langs": ["fr"]},
            ORGANIC_CODES,
        ),
        # handling of '-'
        ({"q": 'labels:"en:no-lactose"', "langs": ["fr"]}, NO_LACTOSE_CODES),
        # synonyms on label field
        ({"q": 'labels:"organically grown"'}, ORGANIC_CODES),
        # search a field
        ({"q": "product_name:brown sugar"}, BROWN_SUGAR_CODES),
        ({"q": 'product_name:"brown sugar"'}, BROWN_SUGAR_CODES),
        ({"q": "product_name:Sucre roux", "langs": ["fr"]}, BROWN_SUGAR_CODES),
        ({"q": 'product_name:"Sucre roux"', "langs": ["fr"]}, BROWN_SUGAR_CODES),
        # search in multiple fields
        ({"q": '"brown sugar" organic'}, ["3012345670005"]),
        # search can use main language as fallback
        ({"q": "Lactose", "langs": ["fr", "main"]}, ["3012345670003"]),
        ({"q": "product_name:Lactose", "langs": ["fr", "main"]}, ["3012345670003"]),
        (
            {"q": '"No Lactose Granulated Sugar"', "langs": ["fr", "main"]},
            ["3012345670003"],
        ),
        # without main fallback, no result
        ({"q": "Lactose", "langs": ["fr"]}, []),
    ],
)
def test_search_full_text(req_type, req, codes, sample_data, test_client):
    _, data = do_search(test_client, req_type, req)
    assert set(hits_attr(data, "code")) == set(codes)


def test_extra_params_rejected(test_client):
    # lang instead of langs
    resp = test_client.get("/search?sort_by=created_t&lang=fr")
    assert resp.status_code == 422
    assert resp.json() == {
        "detail": [
            {
                "type": "extra_forbidden",
                "loc": ["query", "lang"],
                "msg": "Extra inputs are not permitted",
                "input": "fr",
            }
        ]
    }
    resp = test_client.post("/search", json=dict(sort_by="created_t", lang="fr"))
    assert resp.status_code == 422
    assert resp.json() == {
        "detail": [
            {
                "type": "extra_forbidden",
                "loc": ["body", "lang"],
                "msg": "Extra inputs are not permitted",
                "input": "fr",
            }
        ]
    }


@pytest.mark.parametrize(
    "req_type,charts",
    [
        ("GET", "categories,labels,unique_scans_n:completeness"),
        (
            "POST",
            [
                {"type": "DistributionChart", "field": "categories"},
                {"type": "DistributionChart", "field": "labels"},
                {"type": "ScatterChart", "x": "unique_scans_n", "y": "completeness"},
            ],
        ),
    ],
)
def test_simple_charts(req_type, charts, sample_data, test_client):
    params = {"sort_by": "created_t", "langs": ["en"], "charts": charts}
    _, data = do_search(test_client, req_type, params)
    # does not alter search results
    assert data["count"] == 6
    assert set(hits_attr(data, "code")) == set(ALL_CODES)
    # charts are there
    charts = data["charts"]
    assert set(charts.keys()) == set(
        ["categories", "labels", "unique_scans_n:completeness"]
    )
    assert set(c["title"] for c in charts.values()) == set(
        ["categories", "labels", "unique_scans_n x completeness"]
    )
    assert charts["categories"]["data"][0]["values"] == [
        # en:brown-sugars is not in the test taxonomy
        {"category": "en:brown-sugars", "amount": 2},
        {"category": "Granulated sugars", "amount": 4},
        {"category": "Sugars", "amount": 6},
        {"category": "Sweeteners", "amount": 6},
    ]
    assert charts["labels"]["data"][0]["values"] == [
        {"category": "No lactose", "amount": 2},
        {"category": "Organic", "amount": 3},
    ]
    assert list_of_dict_to_comparable(
        charts["unique_scans_n:completeness"]["data"][0]["values"]
    ) == list_of_dict_to_comparable(
        [
            {"unique_scans_n": 600, "completeness": 0.5874999999999999},
            {"unique_scans_n": 500, "completeness": 0.5874999999999999},
            {"unique_scans_n": 400, "completeness": 0.5874999999999999},
            {"unique_scans_n": 300, "completeness": 0.5874999999999999},
            {"unique_scans_n": 200, "completeness": 0.5874999999999999},
            {"unique_scans_n": 100, "completeness": 0.5874999999999999},
        ]
    )


def test_charts_bad_fields_fails(test_client):
    # non existing in distribution chart
    params = {"sort_by": "created_t", "langs": ["en"]}
    resp, _ = do_search(
        test_client, "GET", dict(params, charts=["non_existing_field"]), code=422
    )
    assert "Unknown field name in facets/charts" in resp.text
    assert "non_existing_field" in resp.text
    # non agg in distribution chart
    resp, _ = do_search(
        test_client, "GET", dict(params, charts=["unique_scans_n"]), code=422
    )
    assert "Non aggregation field name in facets/charts" in resp.text
    assert "unique_scans_n" in resp.text
    # non numeric in scatter chart
    resp, _ = do_search(
        test_client, "GET", dict(params, charts=["labels:categories"]), code=422
    )
    assert "Non numeric field name" in resp.text
    assert "labels" in resp.text
    assert "categories" in resp.text
    # non existing in scatter chart
    resp, _ = do_search(
        test_client,
        "GET",
        dict(params, charts=["non_existing_field:unique_scans_n"]),
        code=422,
    )
    assert "Unknown field name" in resp.text
    assert "non_existing_field" in resp.text


@pytest.mark.parametrize("req_type", GET_POST)
def test_multi_lang(req_type, sample_data, test_client):
    _, data = do_search(test_client, req_type, {"q": "roux", "langs": ["en", "fr"]})
    assert set(hits_attr(data, "code")) == set(BROWN_SUGAR_CODES)
    _, data = do_search(
        test_client, req_type, {"q": "product_name:roux", "langs": ["en", "fr"]}
    )
    assert set(hits_attr(data, "code")) == set(BROWN_SUGAR_CODES)


@pytest.mark.parametrize("req_type", GET_POST)
def test_simple_facets(req_type, sample_data, test_client):
    params = {
        "sort_by": "created_t",
        "langs": ["en"],
        "facets": ["labels", "categories"],
    }
    _, data = do_search(test_client, req_type, params)
    # does not alter search results
    assert data["count"] == 6
    assert set(hits_attr(data, "code")) == set(ALL_CODES)
    # facets are there
    facets = data["facets"]
    assert set(facets.keys()) == {"labels", "categories"}
    assert list_of_dict_to_comparable(
        facets["labels"]["items"]
    ) == list_of_dict_to_comparable(
        [
            {"key": "en:organic", "name": "Organic", "count": 3, "selected": False},
            {
                "key": "en:no-lactose",
                "name": "No lactose",
                "count": 2,
                "selected": False,
            },
        ]
    )
    assert list_of_dict_to_comparable(
        facets["categories"]["items"]
    ) == list_of_dict_to_comparable(
        [
            {"key": "en:sugars", "name": "Sugars", "count": 6, "selected": False},
            {
                "key": "en:sweeteners",
                "name": "Sweeteners",
                "count": 6,
                "selected": False,
            },
            {
                "key": "en:granulated-sugars",
                "name": "Granulated sugars",
                "count": 4,
                "selected": False,
            },
            {
                "key": "en:brown-sugars",
                "name": "en:brown-sugars",
                "count": 2,
                "selected": False,
            },
        ]
    )


@pytest.mark.parametrize("req_type", GET_POST)
def test_facets_bad_fields_fails(req_type, test_client):
    params = {"sort_by": "created_t", "langs": ["en"]}
    # non existing field
    resp, _ = do_search(
        test_client, req_type, dict(params, facets=["non_existing_field"]), code=422
    )
    assert "Unknown field name in facets/charts" in resp.text
    assert "non_existing_field" in resp.text
    # non agg field
    resp, _ = do_search(
        test_client, req_type, dict(params, facets=["unique_scans_n"]), code=422
    )
    assert "Non aggregation field name in facets/charts" in resp.text
    assert "unique_scans_n" in resp.text


@pytest.mark.parametrize("req_type", GET_POST)
def test_pagination(req_type, sample_data, test_client):
    params = {"sort_by": "code", "langs": ["en"]}
    _, data = do_search(test_client, req_type, dict(params, page_size=2))
    assert data["count"] == 6
    assert data["page_size"] == 2
    assert data["page_count"] == 3
    assert hits_attr(data, "code") == ALL_CODES[:2]
    _, data = do_search(test_client, req_type, dict(params, page_size=2, page=3))
    assert hits_attr(data, "code") == ALL_CODES[4:]
    # uneven end
    _, data = do_search(test_client, req_type, dict(params, page_size=5, page=2))
    assert data["page_count"] == 2
    assert hits_attr(data, "code") == ALL_CODES[-1:]
    # out of range
    _, data = do_search(test_client, req_type, dict(params, page_size=2, page=20))
    assert hits_attr(data, "code") == []


@pytest.mark.parametrize("req_type", GET_POST)
def test_debug_infos(req_type, sample_data, test_client):
    params = {
        "q": "categories:organic",
        "langs": ["en"],
        "facets": ["labels"],
        "debug_info": ["es_query", "lucene_query", "aggregations"],
    }
    _, data = do_search(test_client, req_type, params)
    assert set(data["debug"].keys()) == {"lucene_query", "es_query", "aggregations"}


@pytest.mark.parametrize("req_type", GET_POST)
def test_fields(req_type, sample_data, test_client):
    params = {"sort_by": "code", "langs": ["en"], "fields": ["code", "product_name"]}
    _, data = do_search(test_client, req_type, params)
    assert data["count"] == 6
    assert hits_attr(data, "code") == ALL_CODES
    # we only get code and product_name
    assert set(
        attributes for result in data["hits"] for attributes in result.keys()
    ) == {"_score", "code", "product_name"}


def do_chart(test_client, req_type, *charts, code=200, **params):
    if req_type == "GET":
        params["charts"] = ",".join(charts)
    else:
        params["charts"] = [dict(zip(("x", "y"), c.split(":"))) for c in charts]
    return do_search(test_client, req_type, params, code=code, path="/chart")


def chart_values(data, key="unique_scans_n:completeness"):
    return data["charts"][key]["data"][0]["values"]


@pytest.mark.parametrize("req_type", GET_POST)
def test_chart_all_points(req_type, sample_data, test_client):
    _, data = do_chart(
        test_client, req_type, "unique_scans_n:completeness", sort_by="created_t"
    )
    assert data["hits"] == []
    assert data["count"] == 6
    assert list(data["charts"].keys()) == ["unique_scans_n:completeness"]
    assert data["charts"]["unique_scans_n:completeness"]["title"] == (
        "unique_scans_n x completeness"
    )
    assert len(chart_values(data)) == 6


@pytest.mark.parametrize("req_type", GET_POST)
def test_chart_several_charts(req_type, sample_data, test_client):
    _, data = do_chart(
        test_client,
        req_type,
        "unique_scans_n:completeness",
        "nutriments.energy-kj_100g:completeness",
        sort_by="created_t",
        debug_info="es_query" if req_type == "GET" else ["es_query"],
    )
    assert list(data["charts"].keys()) == [
        "unique_scans_n:completeness",
        "nutriments.energy-kj_100g:completeness",
    ]
    assert len(chart_values(data)) == 6
    assert chart_values(data, "nutriments.energy-kj_100g:completeness") == []
    assert data["count"] == 6
    assert data["debug"]["es_query"]["_source"] == [
        "completeness",
        "nutriments.energy-kj_100g",
        "unique_scans_n",
    ]


@pytest.mark.parametrize("req_type", GET_POST)
def test_chart_max_entries_keeps_sorted_head(req_type, sample_data, test_client):
    _, data = do_chart(
        test_client,
        req_type,
        "unique_scans_n:completeness",
        max_entries=2,
        sort_by="-unique_scans_n",
    )
    assert [v["unique_scans_n"] for v in chart_values(data)] == [600, 500]
    assert data["count"] == 6


@pytest.mark.parametrize("req_type", GET_POST)
def test_chart_skips_docs_without_values(req_type, sample_data, test_client):
    _, data = do_chart(
        test_client,
        req_type,
        "nutriments.energy-kj_100g:completeness",
        sort_by="created_t",
    )
    assert chart_values(data, "nutriments.energy-kj_100g:completeness") == []
    assert data["count"] == 0


@pytest.mark.parametrize("req_type", GET_POST)
def test_chart_with_query(req_type, sample_data, test_client):
    _, data = do_chart(test_client, req_type, "unique_scans_n:completeness", q="brown")
    assert len(chart_values(data)) == 2
    assert data["count"] == 2


@pytest.mark.parametrize("req_type", GET_POST)
def test_chart_debug_info(req_type, sample_data, test_client):
    _, data = do_chart(
        test_client,
        req_type,
        "unique_scans_n:completeness",
        max_entries=3,
        sort_by="created_t",
        debug_info="es_query" if req_type == "GET" else ["es_query"],
    )
    es_query = data["debug"]["es_query"]
    assert es_query["size"] == 3
    assert es_query["_source"] == ["completeness", "unique_scans_n"]


@pytest.mark.parametrize("req_type", GET_POST)
def test_chart_bad_params_fail(req_type, sample_data, test_client):
    args = (test_client, req_type, "unique_scans_n:completeness")
    kwargs = {"code": 422, "sort_by": "created_t"}
    resp, _ = do_chart(*args, max_entries=10_001, **kwargs)
    assert "less_than_equal" in resp.text
    resp, _ = do_chart(test_client, req_type, "labels:categories", **kwargs)
    assert "Non numeric field name" in resp.text
    resp, _ = do_chart(test_client, req_type, "unknown_field:completeness", **kwargs)
    assert "Unknown field name" in resp.text
    resp, _ = do_chart(*args, page=2, **kwargs)
    assert "extra_forbidden" in resp.text


def test_chart_post_needs_a_chart(sample_data, test_client):
    resp, _ = do_chart(test_client, "POST", code=422, sort_by="created_t")
    assert "too_short" in resp.text


def test_chart_get_needs_q_or_sort_by(sample_data, test_client):
    resp, _ = do_chart(test_client, "GET", "unique_scans_n:completeness", code=422)
    assert "`sort_by` must be provided when `q` is missing" in resp.text


def test_chart_get_without_chart_fails(sample_data, test_client):
    resp, _ = do_search(
        test_client, "GET", {"sort_by": "created_t"}, code=422, path="/chart"
    )
    assert "Field required" in resp.text
    resp, _ = do_search(
        test_client,
        "GET",
        {"sort_by": "created_t", "charts": "unique_scans_n"},
        code=422,
        path="/chart",
    )
    assert "xfield:yfield" in resp.text


def langs_filter_sample():
    """Sample products available in different languages"""
    data = [
        Product(
            code="9900000000001",
            product_name_en="German Apple",
            categories_tags=["en:fruits"],
            languages_codes=["de", "en"],
        ),
        Product(
            code="9900000000002",
            product_name_fr="Pain",
            categories_tags=["en:breads"],
            languages_codes=["fr", "en"],
        ),
        Product(
            code="9900000000003",
            product_name_en="English Tea",
            categories_tags=["en:beverages"],
            languages_codes=["en"],
        ),
    ]
    created_t = 1537090000
    modified_t = 1700525044
    for i, product in enumerate(data):
        product["created_t"] = created_t - i * 86400
        product["last_modified_t"] = modified_t + i * 86400
        product["unique_scans_n"] = (i + 1) * 10
    return data


@pytest.fixture(params=["test", "production"])
def langs_filter_data(request, data_ingester, index_config, monkeypatch):
    """Exercise both existing lists and the production dictionary preprocessor."""
    data = langs_filter_sample()
    if request.param == "production":
        monkeypatch.setattr(
            index_config, "preprocessor", "app.openfoodfacts.DocumentPreprocessor"
        )
        for product in data:
            product["languages_codes"] = {
                language: 1 for language in product["languages_codes"]
            }
    data_ingester(data)
    yield data


@pytest.mark.parametrize("req_type", GET_POST)
@pytest.mark.parametrize(
    "langs,expected_codes",
    [
        (["de"], {"9900000000001"}),
        (["de", " fr", ""], {"9900000000001", "9900000000002"}),
        (["main", "de"], {"9900000000001"}),
    ],
)
def test_filter_by_langs_returns_matching_only(
    req_type, langs, expected_codes, langs_filter_data, test_client
):
    _, data = do_search(
        test_client,
        req_type,
        {"sort_by": "unique_scans_n", "langs": langs, "filter_by_langs": True},
    )
    codes = set(hits_attr(data, "code"))
    assert codes == expected_codes


@pytest.mark.parametrize("req_type", GET_POST)
def test_filter_by_langs_off_returns_all(req_type, langs_filter_data, test_client):
    _, data = do_search(
        test_client,
        req_type,
        {"sort_by": "unique_scans_n", "langs": ["de"]},
    )
    assert data["count"] == 3
    codes = set(hits_attr(data, "code"))
    assert codes == {"9900000000001", "9900000000002", "9900000000003"}
