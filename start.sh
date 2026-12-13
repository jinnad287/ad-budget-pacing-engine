#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install -q -r backend/requirements.txt
if [ ! -d frontend/node_modules ]; then npm --prefix frontend ci; fi
if [ ! -f .pgdata/PG_VERSION ]; then
  initdb -D .pgdata -A trust -U adpulse --no-locale -E UTF8
fi
source ./local-env.sh
if ! pg_ctl -D .pgdata status >/dev/null; then
  pg_ctl -D .pgdata -l .pgdata/log -o "-k '$PGHOST' -h '' -p 55435" start
fi
python db/seed.py
pids=()
cleanup(){ for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT
trap 'exit 0' INT TERM
python -m uvicorn main:app --app-dir mock-ads-api --port 8001 &
pids+=($!)
python -m uvicorn backend.app.main:app --port 8000 &
pids+=($!)
(cd frontend && exec node node_modules/@angular/cli/bin/ng.js serve --host 127.0.0.1 --proxy-config proxy.json) &
pids+=($!)
while true; do
  for pid in "${pids[@]}"; do kill -0 "$pid" 2>/dev/null || exit 1; done
  sleep 2
done
