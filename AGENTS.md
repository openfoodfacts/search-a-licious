# Instructions for coding agents

Search-a-licious is a search API (Python, FastAPI, Elasticsearch, Redis) with a
set of web components (TypeScript, Lit).

## Layout

* `app/`: the API, the import and the update daemon (`python3 -m app --help`)
* `frontend/`: the web components
* `data/config/openfoodfacts.yml`: the search configuration used in production
* `tests/unit`, `tests/int`: backend tests, without and with Elasticsearch
* `docs/`: the documentation, built with MkDocs in strict mode (a broken link
  fails the build)

## Commands

Everything runs in Docker. See
[how to install](docs/devs/how-to-install.md) for the first setup.

| Command | What it does |
|---|---|
| `make build`, `make up`, `make down` | build, start and stop the services |
| `make test_api_unit` | backend unit tests |
| `make test_api_integration` | backend tests with Elasticsearch and Redis |
| `make test_front` | web component tests |
| `make check` | all the pre-commit hooks (black, flake8, isort, mypy, front-end checks, translations) |

`args` is passed to pytest, for instance `make test_api_unit args='-k health'`.

The backend needs Python 3.12 or later.

## Making a change

* The pull request title follows
  [Conventional Commits](https://www.conventionalcommits.org/)
  (`fix(search): …`, `docs: …`), it is checked.
* Keep a pull request about one thing, and its description short.
* Add a test that fails without the change.
* A new setting of the configuration is described in `app/config/models.py`, and
  shows in `tests/unit/data/test_prod_config_openfoodfacts.json`.
* The schema files in `docs/users/ref-config` and `docs/users/ref-settings` are
  generated when the documentation is built: do not edit them.
* A change of the Elasticsearch mapping needs the data to be imported again: say
  so in the pull request.

## Take care

Merging to `main` deploys staging, and pushing a `v*` tag deploys production.
