import pytest

import app.config

BASE_CONFIG = """
indices:
    test:
        index:
            number_of_replicas: 1
            number_of_shards: 1
            name: test_index
            id_field_name: mykey
            last_modified_field_name: last_modified
        fields:
            mykey:
                required: true
                type: keyword
            mybool:
                required: true
                type: bool
            last_modified:
                required: true
                type: date
            mytext:
                full_text_search: true
                type: text_lang
            myagg:
                required: true
                type: keyword
                bucket_agg: true
            myobj:
                type: object
                fields:
                    sub_float:
                        type: float
                    sub_kw:
                        type: keyword

            # more fields
        supported_langs: ["en", "fr"]
        taxonomy:
            sources: []
            exported_langs: []
            index:
                number_of_replicas: 1
                number_of_shards: 1
                name: test_taxonomy
        document_fetcher: app._import.BaseDocumentFetcher
default_index: test
"""

AGGS_FIELDS = """
            other_agg:
                type: keyword
                bucket_agg: true
            more_agg:
                type: keyword
                bucket_agg: true
            somuch_agg:
                type: keyword
                bucket_agg: true
"""

RESERVED_FIELDS = """
            last_indexed_datetime:
                type: date
            _id:
                type: keyword
"""


def _config_with_aggs(tmpdir, facets=""):
    my_config = tmpdir / "config.yaml"
    conf_content = BASE_CONFIG.replace("        # more fields\n", AGGS_FIELDS)
    conf_content = conf_content.replace("        # facets\n", facets + "\n")
    open(my_config, "w").write(conf_content)
    return my_config


def test_loading_config(tmpdir):
    conf_file = _config_with_aggs(tmpdir)
    # just test it loads for now
    app.config.Config.from_yaml(conf_file)
    # TODO add asserts on config


def test_reserved_field_names(tmpdir):
    """Test we can't use a reserved field name"""
    my_config = tmpdir / "config.yaml"
    conf_content = BASE_CONFIG.replace("        # more fields\n", RESERVED_FIELDS)
    open(my_config, "w").write(conf_content)
    with pytest.raises(ValueError) as excinfo:
        app.config.Config.from_yaml(my_config)
    assert "last_indexed_datetime" in str(excinfo.value)
    assert "_id" in str(excinfo.value)


def test_range_aggregation_suffix_is_reserved(tmpdir):
    """A field name ending like a range facet aggregation would replace its facet"""
    my_config = tmpdir / "config.yaml"
    conf_content = BASE_CONFIG.replace(
        "        # more fields\n",
        """
            scans_n__range:
                type: keyword
                bucket_agg: true
""",
    )
    open(my_config, "w").write(conf_content)
    with pytest.raises(ValueError) as excinfo:
        app.config.Config.from_yaml(my_config)
    assert "scans_n__range" in str(excinfo.value)


NUMERIC_TYPES = [
    "half_float",
    "scaled_float",
    "float",
    "double",
    "short",
    "integer",
    "long",
    "unsigned_long",
]


@pytest.mark.parametrize("field_type", list(app.config.FieldType))
def test_is_numeric(field_type):
    assert field_type.is_numeric() == (field_type.value in NUMERIC_TYPES)


@pytest.mark.parametrize("field_type", NUMERIC_TYPES)
def test_bucket_agg_is_accepted_on_every_numeric_type(field_type):
    field = app.config.FieldConfig(type=field_type, bucket_agg=True)
    assert field.bucket_agg


def test_bucket_agg_is_refused_on_text():
    with pytest.raises(ValueError, match="bucket_agg"):
        app.config.FieldConfig(type="text", bucket_agg=True)


def test_shard_size_requires_bucket_aggregation():
    with pytest.raises(ValueError, match="shard_size requires bucket_agg"):
        app.config.FieldConfig(type="keyword", shard_size=100)


@pytest.mark.parametrize("value", [0, -1])
def test_shard_size_must_be_positive(value):
    with pytest.raises(ValueError):
        app.config.FieldConfig(type="keyword", bucket_agg=True, shard_size=value)
