ARG PYTHON_VERSION=3.13
ARG POETRY_VERSION=2.5.1
# create off user
ARG USER_UID=1000
ARG USER_GID=$USER_UID
# optionally regenerate poetry lock file before building
# Note: this means that you have to update the poetry.lock file in your local repo
# before committing changes, otherwise it will be out of sync
# it is sometimes necessary as you might not be able to build the image otherwise.
ARG POETRY_REGEN_LOCK=0

# base python setup
# -----------------
FROM python:$PYTHON_VERSION-slim AS python-base
RUN apt-get update && \
    apt-get install --no-install-suggests --no-install-recommends -y curl && \
    apt-get autoremove --purge && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*
ARG POETRY_VERSION
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on \
    PIP_DEFAULT_TIMEOUT=100 \
    PYSETUP_PATH="/opt/pysetup" \
    VENV_PATH="/opt/pysetup/.venv" \
    POETRY_HOME="/opt/poetry" \
    POETRY_VERSION=$POETRY_VERSION \
    POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_NO_INTERACTION=1
ENV PATH="$POETRY_HOME/bin:$VENV_PATH/bin:$PATH"

# building packages
# -----------------
FROM python-base AS builder-base
ARG POETRY_REGEN_LOCK
RUN curl -sSL https://install.python-poetry.org | python3 -
WORKDIR $PYSETUP_PATH
# we need README.md for poetry check
COPY poetry.lock  pyproject.toml README.md ./
RUN if [ "$POETRY_REGEN_LOCK" = "1" ]; then poetry lock --regenerate; fi
RUN  poetry check --lock || \
  ( echo "Poetry.lock is outdated, please run make update_poetry_lock" && false )
RUN poetry install --without dev

# This is our final image
# ------------------------
FROM python-base AS runtime
COPY --from=builder-base $VENV_PATH $VENV_PATH
COPY --from=builder-base $POETRY_HOME $POETRY_HOME
RUN poetry config virtualenvs.create false
ENV POETRY_VIRTUALENVS_IN_PROJECT=false

# create some folders, to later ensure right ownership
RUN mkdir -p /opt/search/data && \
    mkdir -p /opt/search/synonyms

# create off user
ARG USER_UID
ARG USER_GID
RUN groupadd -g $USER_GID off && \
    useradd -u $USER_UID -g off -m off && \
    mkdir -p /home/off && \
    mkdir -p /opt/search && \
    chown off:off -R /opt/search /home/off
COPY --chown=off:off app /opt/search/app

COPY docker/docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

COPY --chown=off:off poetry.lock pyproject.toml /opt/search/

USER off:off
WORKDIR /opt/search
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["uvicorn", "app.api:app", "--proxy-headers", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]


# building dev packages
# ----------------------
FROM builder-base AS builder-dev
ARG POETRY_REGEN_LOCK
WORKDIR $PYSETUP_PATH
# we need README.md for poetry check
COPY poetry.lock  pyproject.toml README.md ./
RUN if [ "$POETRY_REGEN_LOCK" = "1" ]; then poetry lock --regenerate; fi
# full install, with dev packages
RUN poetry check --lock || \
  ( echo "Poetry.lock is outdated, please run make update_poetry_lock" && false )
RUN poetry install

# image with dev tooling
# ----------------------
# This image will be used by default, unless a target is specified in docker-compose.yml
FROM runtime AS runtime-dev
COPY --from=builder-dev $VENV_PATH $VENV_PATH
COPY --from=builder-dev $POETRY_HOME $POETRY_HOME
# Handle possible issue with Docker being too eager after copying files
RUN true
COPY .flake8 pyproject.toml ./
# create folders that we mount in dev to avoid permission problems
USER root
RUN \
    mkdir -p /opt/search/gh_pages /opt/search/docs /opt/search/.cov && \
    chown -R off:off /opt/search/gh_pages /opt/search/docs /opt/search/.cov
USER off
