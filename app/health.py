"""This module contains the health check functions for the application.

It is based upon the `py-healthcheck`_ library.

.. _py-healthcheck: https://github.com/klen/py-healthcheck
"""

import time
from typing import Any

from healthcheck import HealthCheck

from app.checkpoints import get_updates_state, timestamp_ms_from_stream_id
from app.config import get_config
from app.utils import connection, get_logger

logger = get_logger(__name__)

health = HealthCheck()


def test_connect_redis():
    """Test connection to REDIS."""
    logger.debug("health: testing redis connection")
    client = connection.get_redis_probe_client()
    if client.ping():
        return True, "Redis connection check succedded!"
    return False, "Redis connection check failed!"


def test_connect_es():
    """Test connection to ElasticSearch."""
    logger.debug("health: testing es connection")
    # use a derived client, to not replace the shared default one
    es = connection.current_es_client().options(request_timeout=5)
    if es.ping():
        return True, "es0 connection check succedded!"
    return False, "es0 connection check failed!"


def _updates_state_for(
    redis_client: Any, stream_name: str, index_id: str, index_name: str
) -> dict[str, Any]:
    """Build the reported processing state of the update daemon for a stream.

    Missing values are reported as ``None``, and the age of the last message
    read is computed from the timestamp embedded in its stream ID, relative to
    the current time (so that it keeps growing if the daemon stopped).

    :param redis_client: the Redis client
    :param stream_name: the name of the Redis stream
    :param index_id: the ID of the index in the configuration, reported
    :param index_name: the name of the index (the alias), under which the
        daemon records its state
    :return: a dict suitable for JSON serialization
    """
    state = get_updates_state(redis_client, stream_name, index_name)
    last_read_id = state["last_read_id"] if state is not None else None
    pending_events = state["pending_events"] if state is not None else None
    timestamp_ms = timestamp_ms_from_stream_id(last_read_id) if last_read_id else None
    age_seconds = None
    if timestamp_ms is not None:
        # a small clock skew must not produce a negative age
        age_seconds = round(max(0.0, time.time() - timestamp_ms / 1000), 3)
    return {
        "index": index_id,
        "stream": stream_name,
        "last_read_id": last_read_id,
        "last_message_timestamp_ms": timestamp_ms,
        "last_message_age_seconds": age_seconds,
        "pending_events": pending_events,
    }


def read_updates_states() -> list[dict[str, Any]]:
    """Read the processing state of the update daemon, for every stream.

    :return: one dict per stream of every index (the main stream and the other
        streams with a priority), see :func:`_updates_state_for`
    :raises Exception: if the configuration or Redis can not be read
    """
    config = get_config()
    # a probe client gives up quickly: it is only informational, and a scrape
    # must answer before the Prometheus timeout
    redis_client = connection.get_redis_probe_client()
    return [
        _updates_state_for(
            redis_client,
            stream_name,
            index_id,
            index_config.index.name,
        )
        for index_id, index_config in config.indices.items()
        for stream_name, _ in index_config.redis_stream_priorities()
    ]


def test_updates_state():
    """Report the processing state of the update daemon.

    This is informational only, it never makes the application unhealthy: a
    slow or stopped update daemon must not take the search API out of
    rotation. A daemon that stopped shows up as a growing
    ``last_message_age_seconds``.
    """
    logger.debug("health: reporting update daemon state")
    try:
        streams = read_updates_states()
    except Exception:
        # never fail: this check is informational
        logger.warning("health: could not read the update daemon state", exc_info=True)
        return True, {"streams": [], "error": "update daemon state unavailable"}
    # Note that the check result is cached by py-healthcheck (27s by default):
    # the age is therefore the one at capture time
    return True, {"streams": streams}


def _label_value(value: str) -> str:
    """Escape a label value for the Prometheus text format."""
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def render_updates_metrics(streams: list[dict[str, Any]]) -> str:
    """Render the state of the update daemon in the Prometheus text format.

    A value the daemon never recorded is left out (the series is absent),
    so that an alert can tell it from a value of zero.

    :param streams: the states, as returned by :func:`read_updates_states`
    :return: the text to serve to Prometheus
    """
    gauges = (
        (
            "search_updates_last_message_age_seconds",
            "last_message_age_seconds",
            "Age in seconds of the last event read by the update daemon.",
        ),
        (
            "search_updates_pending_events",
            "pending_events",
            "Events read by the update daemon and not processed yet.",
        ),
    )
    lines = []
    for metric, key, help_text in gauges:
        lines.append(f"# HELP {metric} {help_text}")
        lines.append(f"# TYPE {metric} gauge")
        for stream in streams:
            if stream[key] is None:
                continue
            labels = (
                f'index="{_label_value(stream["index"])}",'
                f'stream="{_label_value(stream["stream"])}"'
            )
            lines.append(f"{metric}{{{labels}}} {stream[key]}")
    return "\n".join(lines) + "\n"


health.add_check(test_connect_redis)
health.add_check(test_connect_es)
health.add_check(test_updates_state)
