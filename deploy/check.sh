#!/bin/bash
# Builds and starts the test server in containers, uses it, loses everything, recovers from a backup, and stops it again.
# Runs on GitHub after every push. Also useful on a new server before the real installation. Needs Docker and about 12 GB of free disk space.
# Usage: bash deploy/check.sh
set -euo pipefail
cd "$(dirname "$0")"
for file in .env server.env database.env; do
  if [ -e "$file" ]; then echo "deploy/$file exists. This check only runs in a fresh copy of the project, so that it never touches a real installation." >&2; exit 1; fi
done
export COMPOSE_FILE=compose.yml:compose.testing.yml ASTRO_TEST_PORT="${ASTRO_TEST_PORT:-8443}"
port="$ASTRO_TEST_PORT"
compose() { docker compose "$@"; }
step() { echo; echo "== $*"; }
finish() {
  code=$?
  if [ $code -ne 0 ]; then compose ps -a || true; compose logs --tail 60 || true; fi
  compose down --volumes --remove-orphans > /dev/null 2>&1 || true
  rm -rf .env server.env database.env "$outside"
  exit $code
}
trap finish EXIT
outside="$(mktemp -d)"

bash ./new-secrets.sh localhost check@example.com "Check" > /dev/null
step "Building the image, fetching the models, preparing the database and starting"
bash ./start-testing.sh
docker image inspect astrolaabh/server:1.0.0 --format 'Image size: {{.Size}} bytes, runs as {{.Config.User}}'
compose ps

step "HTTPS through the proxy, with the certificate that the app would accept"
code="$(compose exec -T api python -m app.localenv certificate)"
shown="$(openssl s_client -connect localhost:$port < /dev/null 2> /dev/null | openssl x509 -noout -fingerprint -sha256 | cut -d= -f2)"
[ "$code" = "$shown" ] || { echo "The proxy shows another certificate: $shown instead of $code"; exit 1; }
curl -fsSk https://localhost:$port/ready; echo
curl -fsSk https://127.0.0.1:$port/ready > /dev/null && echo "It also answers when only its number is known, as in an office network"
headers="$(curl -sSkI -X GET https://localhost:$port/health)"
grep -qi '^strict-transport-security' <<< "$headers" && grep -qi '^x-content-type-options: nosniff' <<< "$headers"
[ "$(curl -sSk -o /dev/null -w '%{http_code}' https://localhost:$port/api/v1/conversations)" = 401 ] && echo "Without a sign-in nothing is shown"

step "The application's database login cannot change tables or read past its rights"
compose exec -T api python - <<'PY'
from sqlalchemy import create_engine, text
from app.core.config import get_settings
with create_engine(get_settings().database_url).connect() as c:
    assert c.scalar(text("select count(*) from conversations")) == 0, "rows are visible without a scope"
    for statement in ("create table intruder (id int)", "drop table conversations", "alter table audit_logs disable trigger all"):
        try:
            c.execute(text(statement))
        except Exception as e:
            c.rollback()
            print("refused:", statement, "-", type(e.__cause__).__name__)
        else:
            raise SystemExit(f"allowed: {statement}")
PY

step "Real use: a chat export, screenshots and a transcript go through reading, analysis and reports"
compose exec -T api python -m app.demo load --server http://127.0.0.1:8000 --only "${SAMPLES:-wa02,ca02}"
compose exec -T worker python -m app.worker.runner --check && echo "The worker reports that it is running"
sql() { compose exec -T db psql -h 127.0.0.1 -U postgres -d astrolaabh -Atc "$1" | tr -d '\r'; }
[ "$(sql 'select count(*) from analyses where model_version_id is null')" = 0 ] || { echo "An analysis was made without the language model"; exit 1; }
sql "select 'Analysed with ' || v.model_key || ', score ' || coalesce(round(a.overall_score::numeric, 1)::text, 'none') || ', ' || (a.timings->>'model_calls') || ' questions to the model in ' || (a.timings->>'model_seconds') || ' s' from analyses a join model_versions v on v.id = a.model_version_id"

step "A restart keeps everything"
compose restart api worker > /dev/null
for _ in $(seq 40); do curl -fsSk https://localhost:$port/ready > /dev/null 2>&1 && break; sleep 2; done
curl -fsSk https://localhost:$port/ready; echo
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'

step "Another administrator, for the case that the last one has lost the password"
compose run --rm -T prepare python -m app.seed --admin-email second-admin@example.com --admin-name "Second Admin"
[ "$(sql "select count(*) from users where role_id = 'admin'")" = 2 ] && echo "There are two administrators now"

step "The worst case: a new, empty server, and only the saved secrets and one backup are left"
messages() { sql "select count(*) from utterances"; }
before="$(messages)"
[ "$before" -gt 0 ]
compose exec -T backup python -m app.backup create --folder /backups
name="$(compose exec -T backup sh -c 'ls -1 /backups | tail -1' | tr -d '\r')"
compose exec -T backup tar -c -C /backups "$name" > "$outside/backup.tar"
compose down > /dev/null 2>&1
docker volume rm astrolaabh-testing_database astrolaabh-testing_files astrolaabh-testing_runtime astrolaabh-testing_backups > /dev/null
bash ./start-testing.sh
[ "$(messages)" = 0 ] && echo "The new server knows no messages"
compose exec -T backup tar -x -C /backups < "$outside/backup.tar"
bash ./recover.sh "$name"
[ "$(messages)" = "$before" ] && echo "All $before messages are back"
compose exec -T api python - <<'PY'
import hashlib

import httpx
from sqlalchemy import select

from app import models as m
from app.core import storage
from app.core.db import session_scope
from app.demo import Phone

with session_scope() as s:
    files = [tuple(row) for table in (m.Media, m.KnowledgeVersion) for row in s.execute(select(table.storage_key, table.size, table.sha256))]
assert files, "no stored files"
for key, size, digest in files:
    assert hashlib.sha256(storage.read_all(key, size)).hexdigest() == digest, key
print(f"All {len(files)} stored files open and are unchanged")
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=60) as http:
    phone = Phone(http, "demo.manager@example.com")
    found = phone("GET", "/conversations?demo=true")
    assert found["total"] > 0 and phone("GET", "/audit/verify")["intact"]
    print(f"A manager sees {found['total']} conversations again, and the audit history is complete")
PY
echo
echo "The container setup works."
