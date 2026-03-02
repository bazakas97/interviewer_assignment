#!/bin/sh
set -e

if [ -n "$POSTGRES_DB" ] && [ -n "$POSTGRES_HOST" ]; then
  echo "Waiting for PostgreSQL..."
  python - <<'PY'
import os
import time
import psycopg

host = os.environ.get("POSTGRES_HOST", "db")
port = int(os.environ.get("POSTGRES_PORT", "5432"))
user = os.environ.get("POSTGRES_USER", "postgres")
password = os.environ.get("POSTGRES_PASSWORD", "postgres")
dbname = os.environ.get("POSTGRES_DB", "postgres")
sslmode = os.environ.get("POSTGRES_SSLMODE", "prefer")

for attempt in range(1, 31):
    try:
        conn = psycopg.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            dbname=dbname,
            connect_timeout=3,
            sslmode=sslmode,
        )
        conn.close()
        print("PostgreSQL is ready.")
        break
    except Exception as exc:  # noqa: BLE001
        if attempt == 30:
            raise
        print(f"DB not ready ({exc}), retrying... {attempt}/30")
        time.sleep(2)
PY
fi

python manage.py migrate --noinput

if [ -n "$DJANGO_API_USERNAME" ] && [ -n "$DJANGO_API_PASSWORD" ]; then
  python manage.py create_api_user \
    --username "$DJANGO_API_USERNAME" \
    --password "$DJANGO_API_PASSWORD"
fi

exec "$@"
