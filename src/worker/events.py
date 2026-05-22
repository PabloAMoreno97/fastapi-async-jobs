"""Helpers for publishing job events to Redis pub/sub."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any


def channel_for(job_id: str) -> str:
    """Return the Redis pub/sub channel name for a given job id."""
    return f"job:{job_id}:events"


def publish_event(redis_client: Any, job_id: str, event: dict[str, Any]) -> int:
    """Publish a JSON-encoded event payload to the job's channel.

    Returns the number of subscribers that received the message.
    """
    payload = dict(event)
    payload.setdefault("job_id", job_id)
    payload.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    body = json.dumps(payload, default=str)
    receivers = redis_client.publish(channel_for(job_id), body)
    try:
        return int(receivers)
    except (TypeError, ValueError):
        return 0
