# fastapi-async-jobs

A production-ready REST API demonstrating **event-driven async file processing**
with FastAPI, Celery, Redis pub/sub, and WebSockets.

## Architecture

```
Client
  |
  | HTTP POST /jobs  (multipart CSV/XLSX)
  v
FastAPI (uvicorn)
  |-- saves file to shared volume
  |-- inserts Job row (status=pending)
  |-- enqueues process_file_job via Celery
  |
  | WS /ws/jobs/{id}  (real-time progress)
  v
Redis pub/sub  <----  Celery Worker
                         |-- reads file with pandas
                         |-- runs analyzer
                         |-- updates Job row (done/failed)
                         |-- publishes events to Redis channel
```

## Stack

| Layer | Technology |
|-------|-----------|
| API | FastAPI 0.115, Pydantic v2, Uvicorn |
| Worker | Celery 5.4 |
| Broker / backend | Redis 7 |
| Database (async) | SQLAlchemy 2 + asyncpg + PostgreSQL 16 |
| Database (worker) | SQLAlchemy 2 sync + psycopg2 |
| Migrations | Alembic |
| File analysis | pandas 2.2, openpyxl |
| Tests | pytest, pytest-asyncio, httpx, fakeredis |

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

API available at `http://localhost:8000`.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /jobs | Upload a CSV or XLSX file |
| GET | /jobs | List jobs (paginated, filterable by status) |
| GET | /jobs/{id} | Get a single job with result summary |
| DELETE | /jobs/{id} | Delete a completed/pending/failed job |
| WS | /ws/jobs/{id} | Stream real-time progress events |
| GET | /health | Liveness check (DB + Redis) |

## WebSocket events

Connect to `ws://localhost:8000/ws/jobs/{job_id}` to receive JSON events:

```json
{"event": "snapshot",       "job_id": "...", "status": "pending",  "progress": 0}
{"event": "status_changed", "job_id": "...", "status": "running",  "progress": 10}
{"event": "progress",       "job_id": "...", "status": "running",  "progress": 50}
{"event": "completed",      "job_id": "...", "status": "done",     "progress": 100, "result_summary": {...}}
```

## Running tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -v --basetemp=/tmp/pytest-asyncjobs
```

## Result summary schema

```json
{
  "row_count": 1000,
  "column_count": 5,
  "columns": [
    {"name": "age", "dtype": "int64", "null_count": 0, "unique_count": 45}
  ],
  "numeric_summary": {
    "age": {"mean": 34.2, "std": 12.1, "min": 18.0, "max": 80.0}
  }
}
```
