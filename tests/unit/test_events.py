"""Unit tests for src/worker/events.py."""
from __future__ import annotations

import json

import fakeredis
import pytest

from src.worker.events import channel_for, publish_event


@pytest.fixture
def redis_client():
    return fakeredis.FakeRedis(decode_responses=True)


def test_channel_for_format():
    assert channel_for("abc-123") == "job:abc-123:events"


def test_publish_event_sends_to_correct_channel(redis_client):
    """publish_event must write to the channel matching the job id."""
    pubsub = redis_client.pubsub()
    pubsub.subscribe("job:test-job:events")
    # Drain the subscribe confirmation message.
    pubsub.get_message()

    publish_event(redis_client, "test-job", {"event": "status_changed", "status": "running", "progress": 10})

    msg = pubsub.get_message(timeout=1)
    assert msg is not None
    assert msg["type"] == "message"
    data = json.loads(msg["data"])
    assert data["event"] == "status_changed"
    assert data["job_id"] == "test-job"


def test_publish_event_payload_contains_timestamp(redis_client):
    pubsub = redis_client.pubsub()
    pubsub.subscribe("job:xyz:events")
    pubsub.get_message()

    publish_event(redis_client, "xyz", {"event": "progress", "status": "running", "progress": 50})

    msg = pubsub.get_message(timeout=1)
    data = json.loads(msg["data"])
    assert "timestamp" in data


def test_publish_event_returns_receiver_count(redis_client):
    pubsub = redis_client.pubsub()
    pubsub.subscribe("job:count-test:events")
    pubsub.get_message()

    receivers = publish_event(redis_client, "count-test", {"event": "progress", "status": "running", "progress": 25})
    assert receivers >= 1
