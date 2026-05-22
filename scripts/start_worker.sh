#!/usr/bin/env bash
set -euo pipefail

echo "Starting Celery worker..."
exec celery -A src.worker.celery_app.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    -Q celery
