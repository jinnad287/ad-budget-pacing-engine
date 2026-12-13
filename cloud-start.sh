#!/bin/sh
set -eu
python db/seed.py
unset ADMIN_PASSWORD ADMIN_EMAIL
env -i PATH="$PATH" uvicorn main:app --app-dir mock-ads-api --host 127.0.0.1 --port 8001 &
exec uvicorn backend.cloud:app --host 0.0.0.0 --port "${PORT:-8080}"
