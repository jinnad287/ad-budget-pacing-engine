# Source from the project root after activating Python.
export PGHOST="$(cd .pgdata && pwd -P)" PGUSER=adpulse PGPORT=55435
export DATABASE_URL="postgresql+psycopg:///${PGDATABASE:-postgres}"
export JWT_SECRET="${JWT_SECRET:-$(python -c 'import secrets;print(secrets.token_hex(32))')}"
export FRONTEND_ORIGIN=http://127.0.0.1:4200
export MOCK_URL=http://127.0.0.1:8001

export DEMO_MODE="${DEMO_MODE:-1}"
