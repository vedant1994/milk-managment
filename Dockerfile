FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_DB_PATH=/app/data/db.sqlite3 \
    DJANGO_LOG_DIR=/app/logs

WORKDIR /app

# System packages for ReportLab/Pillow runtime & healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies + Gunicorn WSGI server
COPY requirements.txt /app/
RUN pip install --upgrade pip && \
    pip install -r requirements.txt gunicorn

# Copy application source
COPY . /app/

# Normalize line endings and create writable runtime directories for non-root user
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && \
    chmod +x /app/docker-entrypoint.sh && \
    mkdir -p /app/data /app/backups /app/logs /app/staticfiles && \
    DJANGO_DEBUG=True python manage.py collectstatic --noinput && \
    addgroup --system appgroup && \
    adduser --system --ingroup appgroup appuser && \
    chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD sh -c 'curl -fsS "http://127.0.0.1:${PORT:-8000}/api/health/" || exit 1'

ENTRYPOINT ["/app/docker-entrypoint.sh"]
