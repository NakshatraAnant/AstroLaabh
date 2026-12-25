#!/bin/bash
# Builds and starts the test server with sample data on port 8443. Tries again when the port is busy for a moment, and shows what uses it.
# Another port: ASTRO_TEST_PORT=9443 ./start-testing.sh
# Usage: ./new-secrets.sh localhost you@example.com "Your Name" && ./start-testing.sh
set -euo pipefail
cd "$(dirname "$0")"
export COMPOSE_FILE=compose.yml:compose.testing.yml
port="${ASTRO_TEST_PORT:-8443}"
docker compose build --quiet
for attempt in 1 2 3; do
  if docker compose up -d --wait --wait-timeout 1500; then exit 0; fi
  echo "The start did not finish, attempt $attempt of 3. Programs that listen on port $port right now:" >&2
  { sudo -n ss -Hltnp "( sport = :$port )" || ss -Hltn "( sport = :$port )"; } >&2 2> /dev/null || true
  sleep 10
done
exit 1
