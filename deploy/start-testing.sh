#!/bin/bash
# Builds and starts the test server with sample data. Tries again when a port is busy for a moment, and shows what uses it.
# Usage: ./new-secrets.sh localhost you@example.com "Your Name" && ./start-testing.sh
set -euo pipefail
cd "$(dirname "$0")"
export COMPOSE_FILE=compose.yml:compose.testing.yml
docker compose build --quiet
for attempt in 1 2 3; do
  if docker compose up -d --wait --wait-timeout 1500; then exit 0; fi
  echo "The start did not finish, attempt $attempt of 3. Programs that listen on ports 80 and 443 right now:" >&2
  { sudo -n ss -Hltnp '( sport = :80 or sport = :443 )' || ss -Hltn '( sport = :80 or sport = :443 )'; } >&2 2> /dev/null || true
  sleep 10
done
exit 1
