#!/bin/sh
set -e

if [ -n "${DATABASE_URL}" ]; then
  echo "Waiting for PostgreSQL..."
  python - <<'EOF'
import os, time
import psycopg

url = os.environ["DATABASE_URL"]
for attempt in range(30):
    try:
        with psycopg.connect(url) as conn:
            conn.execute("SELECT 1")
        break
    except Exception:
        time.sleep(1)
else:
    raise SystemExit("PostgreSQL did not become ready in time.")
EOF
fi

python manage.py migrate --noinput
python manage.py compilemessages -l fa -l en || true
python manage.py collectstatic --noinput

exec "$@"
