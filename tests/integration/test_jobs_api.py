"""Integration tests for the /jobs HTTP endpoints."""
from __future__ import annotations

import io

import pytest
import pytest_asyncio


@pytest.mark.asyncio
async def test_post_job_happy_path_csv(async_client, csv_upload_bytes):
    """POST /jobs with a valid CSV returns 201 and a job_id."""
    response = await async_client.post(
        "/jobs",
        files={"file": ("data.csv", io.BytesIO(csv_upload_bytes), "text/csv")},
    )
    assert response.status_code == 201
    body = response.json()
    assert "job_id" in body
    assert body["status"] in {"pending", "done", "running", "failed"}
    assert body["ws_url"].startswith("/ws/jobs/")


@pytest.mark.asyncio
async def test_post_job_invalid_extension(async_client):
    """POST /jobs with a .txt file returns 400."""
    response = await async_client.post(
        "/jobs",
        files={"file": ("bad.txt", io.BytesIO(b"not a csv"), "text/plain")},
    )
    assert response.status_code == 400
    assert "Unsupported" in response.json()["detail"]


@pytest.mark.asyncio
async def test_post_job_xlsx(async_client, xlsx_upload_bytes):
    """POST /jobs with a valid XLSX returns 201."""
    response = await async_client.post(
        "/jobs",
        files={"file": ("data.xlsx", io.BytesIO(xlsx_upload_bytes), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert response.status_code == 201
    assert "job_id" in response.json()


@pytest.mark.asyncio
async def test_get_job_after_eager_processing(async_client, csv_upload_bytes):
    """After eager Celery processing, GET /jobs/{id} returns done with result_summary."""
    post_resp = await async_client.post(
        "/jobs",
        files={"file": ("data.csv", io.BytesIO(csv_upload_bytes), "text/csv")},
    )
    assert post_resp.status_code == 201
    job_id = post_resp.json()["job_id"]

    get_resp = await async_client.get(f"/jobs/{job_id}")
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["status"] == "done"
    assert body["result_summary"] is not None
    assert body["result_summary"]["row_count"] == 3


@pytest.mark.asyncio
async def test_get_job_not_found(async_client):
    """GET /jobs/{id} with unknown id returns 404."""
    response = await async_client.get("/jobs/nonexistent-id")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_jobs(async_client, csv_upload_bytes):
    """GET /jobs returns a list with total count."""
    await async_client.post(
        "/jobs",
        files={"file": ("a.csv", io.BytesIO(csv_upload_bytes), "text/csv")},
    )
    response = await async_client.get("/jobs")
    assert response.status_code == 200
    body = response.json()
    assert "total" in body
    assert "items" in body
    assert body["total"] >= 1


@pytest.mark.asyncio
async def test_delete_job_done(async_client, csv_upload_bytes):
    """DELETE /jobs/{id} succeeds for a completed job."""
    post_resp = await async_client.post(
        "/jobs",
        files={"file": ("del.csv", io.BytesIO(csv_upload_bytes), "text/csv")},
    )
    job_id = post_resp.json()["job_id"]

    del_resp = await async_client.delete(f"/jobs/{job_id}")
    assert del_resp.status_code == 204

    # Confirm it is gone.
    get_resp = await async_client.get(f"/jobs/{job_id}")
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_job_not_found(async_client):
    """DELETE /jobs/{id} with unknown id returns 404."""
    response = await async_client.delete("/jobs/no-such-job")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_health_endpoint(async_client):
    """GET /health returns status ok with db and redis sub-checks."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["ok"] is True
    assert body["redis"]["ok"] is True
