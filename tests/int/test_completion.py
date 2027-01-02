import pytest


@pytest.mark.parametrize(
    "q,taxonomies,langs,results",
    [
        # simple
        ("organ", "labels", "en", [("en:organic", "Organic", 90)]),
        # no case match
        ("ORGAN", "labels", "en", [("en:organic", "Organic", 90)]),
        # french
        ("biol", "labels", "fr", [("en:organic", "biologique", 90)]),
        # multiple languages
        ("biol", "labels", "en,fr", [("en:organic", "biologique", 90)]),
        # xx added to french
        ("Max H", "labels", "fr", [("en:max-havelaar", "Max Havelaar", 85)]),
        # main for an entry without french
        (
            "Fairtrade/Max H",
            "labels",
            "fr,main",
            [("en:max-havelaar", "Fairtrade/Max Havelaar", 85)],
        ),
        # brands only have an xx name: found in every language
        ("flo", "brands", "en", [("xx:flora", "Flora", 92)]),
        ("flo", "brands", "fr", [("xx:flora", "Flora", 92)]),
        ("flo", "brands", "main", [("xx:flora", "Flora", 92)]),
        ("flo", "brands", "en,fr", [("xx:flora", "Flora", 92)]),
        ("nat&v", "brands", "fr", [("xx:nat-vie", "NAT&vie", 90)]),
        ("haa", "brands", "fr", [("xx:haagen-dazs", "Häagen-Dazs", 86)]),
        # multiple taxonomies
        (
            "fr",
            "labels,categories",
            "en",
            [
                ("en:organic", "From Organic Agriculture", 90),
                ("en:fr-bio-01", "FR-BIO-01", 88),
                ("en:no-artificial-flavors", "free of artificial flavor", 76),
                (
                    "en:fruits-and-vegetables-based-foods",
                    "Fruits and vegetables based foods",
                    64,
                ),
            ],
        ),
        # different answers
        (
            "b",
            "categories",
            "en",
            [
                ("en:biscuits", "biscuit", 89),
                ("en:beverages", "Beverages", 88),
                ("en:chocolate-biscuits", "Biscuit with chocolate", 79),
                ("en:biscuits-and-cakes", "Biscuits and cakes", 79),
                ("en:sweetened-beverages", "Beverages with added sugar", 78),
            ],
        ),
    ],
)
def test_completion(q, taxonomies, langs, results, test_client, synonyms_created):
    response = test_client.get(
        f"/autocomplete?q={q}&langs={langs}&taxonomy_names={taxonomies}&size=5"
    )
    assert response.status_code == 200
    options = response.json()["options"]
    assert len(options) == len(results)
    # only requested taxonomies
    result_taxonomies = set([option["taxonomy_name"] for option in options])
    assert result_taxonomies <= set(taxonomies.split(","))
    # well sorted
    assert sorted([option["score"] for option in options], reverse=True) == [
        option["score"] for option in options
    ]
    # expected results
    completions = [
        (option["id"], option["text"], int(option["score"])) for option in options
    ]
    assert completions == results


@pytest.mark.parametrize(
    "q,taxonomies,langs,results",
    [
        # partial words, in order
        (
            "choc bis",
            "categories",
            "en",
            [
                ("en:chocolate-biscuits", "Chocolate biscuits", 1),
                (
                    "en:digestives-covered-with-chocolate",
                    "Chocolate-covered biscuits",
                    1,
                ),
            ],
        ),
        (
            "bis cak",
            "categories",
            "en",
            [("en:biscuits-and-cakes", "Biscuits and cakes", 1)],
        ),
        (
            "bev sug",
            "categories",
            "en",
            [("en:sweetened-beverages", "Beverages with added sugar", 1)],
        ),
        # inside a name
        (
            "cakes",
            "categories",
            "en",
            [("en:biscuits-and-cakes", "Biscuits and cakes", 2)],
        ),
        # synonyms starting with the input first, each group sorted by name
        (
            "bis",
            "categories",
            "en",
            [
                ("en:biscuits", "Biscuits", 3),
                ("en:biscuits-and-cakes", "Biscuits and cakes", 3),
                ("en:biscuits-and-crackers", "Biscuits and crackers", 3),
                ("en:chocolate-biscuits", "Biscuit with chocolate", 3),
                (
                    "en:digestives-covered-with-chocolate",
                    "Chocolate-covered biscuits",
                    2,
                ),
                ("en:shortbread-cookies", "Shortbread pastry biscuit", 2),
            ],
        ),
        # accents and case are ignored
        (
            "CREME cafe",
            "categories",
            "fr",
            [("en:coffee-creamy-puddings", "Crèmes dessert café", 1)],
        ),
        # only the requested taxonomies
        ("cakes", "labels", "en", []),
        # nothing to search
        ("!!", "categories", "en", []),
    ],
)
def test_completion_contains(
    q, taxonomies, langs, results, test_client, synonyms_created
):
    response = test_client.get(
        "/autocomplete",
        params={
            "q": q,
            "langs": langs,
            "taxonomy_names": taxonomies,
            "match": "contains",
        },
    )
    assert response.status_code == 200
    options = response.json()["options"]
    assert [
        (option["id"], option["text"], option["score"]) for option in options
    ] == results


def test_completion_contains_size(test_client, synonyms_created):
    response = test_client.get(
        "/autocomplete?q=bis&taxonomy_names=categories&match=contains&size=2"
    )
    assert [option["id"] for option in response.json()["options"]] == [
        "en:biscuits",
        "en:biscuits-and-cakes",
    ]
