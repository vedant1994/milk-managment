#!/bin/sh
set -e

MIGRATION_DB_URL="${DATABASE_URL_UNPOOLED:-$DIRECT_DATABASE_URL}"
if [ -n "$MIGRATION_DB_URL" ]; then
    echo "Applying database migrations using unpooled Neon connection..."
    DATABASE_URL="$MIGRATION_DB_URL" python manage.py migrate --noinput
else
    echo "Applying database migrations..."
    python manage.py migrate --noinput
fi

echo "Starting Gunicorn server on port ${PORT:-8000}..."
exec gunicorn milk_hisab.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${GUNICORN_WORKERS:-1}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
