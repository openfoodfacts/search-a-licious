from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app._import import (
    DEFAULT_MAX_ERROR_RATIO,
    MAX_LOGGED_ERRORS,
    _error_kind,
    run_items_import,
)
from tests.cli_utils import runner_invoke


def _bulk_error(i: int, kind: str = "document_parsing_exception") -> dict:
    return {
        "index": {
            "_id": f"{i:05}",
            "status": 400,
            "error": {"type": kind, "reason": "x" * 300},
        }
    }


def _run_import(results, default_config):
    """Run an import where the processes give `results`
    (a list of `(process number, indexed documents, errors)`)"""
    pool = MagicMock()
    pool.return_value.__enter__.return_value = pool.return_value
    # several processes are run by the pool, a single one directly
    pool.return_value.starmap.return_value = results
    with (
        patch("app._import.connection"),
        patch("app._import.generate_index_object"),
        patch("app._import.wait_index_health"),
        patch("app._import.Pool", pool),
        patch("app._import.import_parallel", side_effect=results),
        patch("app._import.update_alias"),
    ):
        return run_items_import(
            Path("items.jsonl"),
            len(results),
            default_config,
            skip_updates=True,
        )


@pytest.mark.parametrize(
    "error, kind",
    [
        (_bulk_error(1), "index/document_parsing_exception"),
        (_bulk_error(1, "mapper_parsing_exception"), "index/mapper_parsing_exception"),
        (
            {"delete": {"status": 500, "error": {"type": "boom", "reason": "x"}}},
            "delete/boom",
        ),
        # the documents that could not be prepared
        (
            {"document_preparation_error": {"id": "1", "error": "ValueError: boom"}},
            "document_preparation_error/ValueError",
        ),
        ({"index": {"status": 400, "error": "mapping"}}, "index/mapping"),
        ({"delete": {"status": 404}}, "delete"),
        ({}, "unknown"),
        ("not a dict", "unknown"),
    ],
)
def test_error_kind(error, kind):
    assert _error_kind(error) == kind


def test_many_errors_are_counted_in_full_and_logged_in_part(default_config, caplog):
    errors = [_bulk_error(i) for i in range(25)]
    with caplog.at_level("INFO"):
        num_errors = _run_import([(0, 100, errors)], default_config)
    assert num_errors == 25
    assert "Encountered 25 errors (the first 10 are shown)" in caplog.text
    assert "'_id': '00009'" in caplog.text
    assert "'_id': '00010'" not in caplog.text
    # the line stays small whatever the number of errors
    line = next(r.getMessage() for r in caplog.records if "Encountered" in r.message)
    assert len(line) < 10 * 700


def test_few_errors_are_all_logged(default_config, caplog):
    errors = [_bulk_error(i) for i in range(3)]
    with caplog.at_level("INFO"):
        assert _run_import([(0, 100, errors)], default_config) == 3
    assert "Encountered 3 errors:" in caplog.text
    assert "the first" not in caplog.text
    assert "'_id': '00002'" in caplog.text


def test_max_logged_errors_is_ten():
    assert MAX_LOGGED_ERRORS == 10


def test_summary_of_the_import(default_config, caplog):
    results = [
        (0, 100, [_bulk_error(1), _bulk_error(2)]),
        (
            1,
            50,
            [
                _bulk_error(3),
                {"document_preparation_error": {"id": "9", "error": "KeyError: 'x'"}},
            ],
        ),
    ]
    with caplog.at_level("INFO"):
        num_errors = _run_import(results, default_config)
    assert num_errors == 4
    assert (
        "Import of the file: 150 documents indexed, 4 errors: "
        "3 x index/document_parsing_exception, "
        "1 x document_preparation_error/KeyError"
    ) in caplog.text


def test_summary_of_an_import_without_error(default_config, caplog):
    with caplog.at_level("INFO"):
        assert _run_import([(0, 7, [])], default_config) == 0
    assert "Import of the file: 7 documents indexed, 0 errors" in caplog.text
    assert "Encountered" not in caplog.text


def _run_full_import(results, default_config, **kwargs):
    """Run a full import, and tell if the alias was moved to the new index.

    :return: the number of errors, and whether the alias was moved
    """
    pool = MagicMock()
    pool.return_value.__enter__.return_value = pool.return_value
    pool.return_value.starmap.return_value = results
    with (
        patch("app._import.connection"),
        patch("app._import.generate_index_object"),
        patch("app._import.wait_index_health"),
        patch("app._import.Pool", pool),
        patch("app._import.import_parallel", side_effect=results),
        patch("app._import.update_alias") as update_alias,
    ):
        num_errors = run_items_import(
            Path("items.jsonl"),
            len(results),
            default_config,
            skip_updates=True,
            **kwargs,
        )
    return num_errors, update_alias.called


def test_alias_is_moved_when_few_documents_failed(default_config):
    # 5 of 105: under the 5% accepted
    errors = [_bulk_error(i) for i in range(5)]
    assert _run_full_import([(0, 100, errors)], default_config) == (5, True)


def test_alias_is_not_moved_when_too_many_documents_failed(default_config, caplog):
    # 25 of 125 documents (20%)
    errors = [_bulk_error(i) for i in range(25)]
    with caplog.at_level("INFO"):
        result = _run_full_import([(0, 100, errors)], default_config)
    assert result == (25, False)
    assert "is NOT moved to the new index" in caplog.text
    assert "25 of 125 documents failed (20.0%), more than the 5.0% accepted" in (
        caplog.text
    )


def test_alias_is_moved_when_errors_are_accepted(default_config):
    errors = [_bulk_error(i) for i in range(25)]
    result = _run_full_import([(0, 100, errors)], default_config, max_error_ratio=0.5)
    assert result == (25, True)


def test_alias_is_moved_whatever_the_errors_with_a_ratio_of_one(default_config):
    errors = [_bulk_error(i) for i in range(99)]
    result = _run_full_import([(0, 1, errors)], default_config, max_error_ratio=1)
    assert result == (99, True)


def test_alias_is_not_moved_when_nothing_was_indexed(default_config, caplog):
    with caplog.at_level("INFO"):
        num_errors, moved = _run_full_import([(0, 0, [])], default_config)
    assert not moved
    # the import must fail even if there was no error to count
    assert num_errors == 1
    assert "no document was indexed" in caplog.text


def test_alias_is_not_moved_when_nothing_was_indexed_even_with_a_ratio_of_one(
    default_config,
):
    errors = [_bulk_error(i) for i in range(3)]
    result = _run_full_import([(0, 0, errors)], default_config, max_error_ratio=1)
    assert result == (3, False)


@pytest.mark.parametrize(
    "args, expected_ratio",
    [
        ([], DEFAULT_MAX_ERROR_RATIO),
        (["--max-error-ratio", "0.2"], 0.2),
        (["--max-error-ratio", "1"], 1),
    ],
)
def test_import_command_passes_the_max_error_ratio(tmp_path, args, expected_ratio):
    data = tmp_path / "items.jsonl"
    data.write_text("{}\n")
    with (
        patch("app.cli.main._get_index_config", return_value=("off", MagicMock())),
        patch("app._import.run_items_import", return_value=0) as run_import,
    ):
        result = runner_invoke("import", str(data), *args)
    assert result.exit_code == 0
    assert run_import.call_args.kwargs["max_error_ratio"] == expected_ratio


def test_import_command_refuses_a_max_error_ratio_above_one(tmp_path):
    data = tmp_path / "items.jsonl"
    data.write_text("{}\n")
    with patch("app._import.run_items_import") as run_import:
        result = runner_invoke("import", str(data), "--max-error-ratio", "2")
    assert result.exit_code != 0
    run_import.assert_not_called()


def test_import_command_fails_when_the_alias_was_not_moved(tmp_path):
    data = tmp_path / "items.jsonl"
    data.write_text("{}\n")
    # run_items_import returns at least 1 when it refuses the new index
    with (
        patch("app.cli.main._get_index_config", return_value=("off", MagicMock())),
        patch("app._import.run_items_import", return_value=1),
    ):
        result = runner_invoke("import", str(data))
    assert result.exit_code == 1
