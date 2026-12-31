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


STREAMS_CONFIG = BASE_CONFIG.replace(
    "        supported_langs:",
    """        redis_stream_name: main
        redis_streams:
          - name: bulk
            priority: 1
          - name: extra
        supported_langs:""",
)


def _load_config(tmp_path, content: str):
    config_file = tmp_path / "config.yml"
    config_file.write_text(content)
    return app.config.Config.from_yaml(config_file)


def test_redis_stream_priorities(tmp_path):
    config = _load_config(tmp_path, STREAMS_CONFIG)
    assert config.indices["test"].redis_stream_priorities() == [
        ("main", 0),
        ("bulk", 1),
        ("extra", 0),
    ]


@pytest.mark.parametrize(
    "old, new, error",
    [
        ("- name: bulk", "- name: main", "should be unique"),
        ("priority: 1", "priority: -1", "greater than or equal to 0"),
        ("priority: 1", "priorty: 1", "Extra inputs are not permitted"),
    ],
)
def test_redis_streams_errors(tmp_path, old, new, error):
    with pytest.raises(ValueError, match=error):
        _load_config(tmp_path, STREAMS_CONFIG.replace(old, new))
