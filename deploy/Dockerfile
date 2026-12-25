# syntax=docker/dockerfile:1.7
# One image for the API, the background worker, database changes and backups. Build it from the project folder:
#   docker build -f deploy/Dockerfile -t astrolaabh/server:1.0.0 .
FROM postgres:16-trixie@sha256:8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084 AS postgres

FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS packages
COPY backend/requirements.lock /tmp/requirements.lock
# Every package must match the checksum in the lock file.
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir --no-deps --require-hashes -r /tmp/requirements.lock
ADD --checksum=sha256:da24a3feb72fefded66cdf2f5ba6c397bcd859836ab17a051cf8606a58c2a532 https://github.com/ggml-org/llama.cpp/releases/download/b13691/llama-b13691-bin-ubuntu-x64.tar.gz /tmp/llama.tar.gz
RUN mkdir /opt/llama && tar -xzf /tmp/llama.tar.gz -C /opt/llama --strip-components=1

FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 libpq5 liblz4-1 libzstd1 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin astro \
 && install -d -o astro -g astro /srv/.runtime /data /models /backups
# Backups need client programs of the same PostgreSQL version as the database.
COPY --from=postgres /usr/lib/postgresql/16/bin/pg_dump /usr/lib/postgresql/16/bin/pg_restore /usr/lib/postgresql/16/bin/psql /usr/local/bin/
COPY --from=packages /opt/venv /opt/venv
COPY --from=packages /opt/llama /opt/llama
COPY backend/app /srv/backend/app
COPY backend/migrations /srv/backend/migrations
COPY backend/alembic.ini /srv/backend/alembic.ini
COPY scripts/setup/fetch_models.py scripts/setup/convert_whisper.py /srv/scripts/setup/
COPY models/manifest.json /srv/models/manifest.json
COPY datasets /srv/datasets
ENV PATH=/opt/venv/bin:$PATH PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp \
    ASTRO_STORAGE_DIR=/data/files ASTRO_TEMP_DIR=/srv/.runtime/tmp ASTRO_MODELS_DIR=/models ASTRO_LLAMA_SERVER=/opt/llama/llama-server
WORKDIR /srv/backend
USER astro
EXPOSE 8000
CMD ["python", "-m", "app.server", "--host", "0.0.0.0", "--port", "8000", "--behind-proxy"]
