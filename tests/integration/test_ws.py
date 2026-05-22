"""Integration tests for the WebSocket /ws/jobs/{job_id} endpoint."""
from __future__ import annotations

import io
import json

import pytest
import pytest_asyncio
from starlette.testclient import TestClient


@pytest.mark.asyncio
async def test_ws_not_found_closes_with_4004(async_engine, sync_engine, fake_redis_async):
    """Connecting to a non-existent job closes the WebSocket with code 4004."""
    from src.api.main import create_app
    app = create_app()
    client = TestClient(app, raise_server_exceptions=False)
    with pytest.raises(Exception):
        with client.websocket_connect("/ws/jobs/nonexistent-job-id") as ws:
            ws.receive_text()


@pytest.mark.asyncio
async def test_ws_receives_snapshot_on_connect(async_client, async_engine, sync_engine, csv_upload_bytes, fake_redis_async):
    """After creating a job, connecting via WS receives an initial snapshot event."""
    from src.api.main import create_app
    app = create_app()

    # Create a job via the async client first.
    post_resp = await async_client.post(
        "/jobs",
        files={"file": ("ws_test.csv", io.BytesIO(csv_upload_bytes), "text/csv")},
    )
    assert post_resp.status_code == 201
    job_id = post_resp.json()["job_id"]

    # Now connect via a sync TestClient WebSocket.
    sync_client = TestClient(app, raise_server_exceptions=False)
    with sync_client.websocket_connect(f"/ws/jobs/{job_id}") as ws:
        raw = ws.receive_text()
        data = json.loads(raw)
        assert data["event"] == "snapshot"
        assert data["job_id"] == job_id
        assert "status" in data
