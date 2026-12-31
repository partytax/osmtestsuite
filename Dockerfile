# syntax=docker/dockerfile:1
FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/partytax/osmtestsuite"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/data/osmtest.db

WORKDIR /app

COPY pyproject.toml README.md ./
COPY osmtest ./osmtest
RUN pip install --no-cache-dir .

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app app \
    && mkdir -p /data \
    && chown app:app /data

USER app:app
EXPOSE 8000
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)" || exit 1

CMD ["gunicorn", "--workers=1", "--worker-class=gthread", "--threads=8", "--bind=0.0.0.0:8000", "--access-logfile=-", "--error-logfile=-", "osmtest.app:application"]
