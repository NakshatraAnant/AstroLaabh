#!/bin/bash
# Builds and starts the test server in containers, uses it, makes and restores a backup, and stops it again.
# Runs on GitHub after every push. Also useful on a new server before the real installation. Needs Docker and about 12 GB of free disk space.
# Usage: bash deploy/check.sh
set -euo pipefail
cd "$(dirname "$0")"
for file in .env server.env database.env; do
  if [ -e "$file" ]; then echo "deploy/$file exists. This check only runs in a fresh copy of the project, so that it never touches a real installation." >&2; exit 1; fi
done
compose() { docker compose -f compose.yml -f compose.testing.yml "$@"; }
step() { echo; echo "== $*"; }
finish() {
  code=$?
  if [ $code -ne 0 ]; then compose ps -a || true; compose logs --tail 60 || true; fi
  compose down --volumes --remove-orphans > /dev/null 2>&1 || true
  rm -f .env server.env database.env
  exit $code
}
trap finish EXIT

bash ./new-secrets.sh localhost check@example.com "Check" > /dev/null
step "Building the image"
compose build --quiet
docker image inspect astrolaabh/server:1.0.0 --format 'Image size: {{.Size}} bytes, runs as {{.Config.User}}'

step "Fetching the models, preparing the database and starting"
compose up -d --wait --wait-timeout 1500
compose ps

step "HTTPS through the proxy, with the certificate that the app would accept"
code="$(compose exec -T api python -m app.localenv certificate)"
shown="$(openssl s_client -connect localhost:443 < /dev/null 2> /dev/null | openssl x509 -noout -fingerprint -sha256 | cut -d= -f2)"
[ "$code" = "$shown" ] || { echo "The proxy shows another certificate: $shown instead of $code"; exit 1; }
curl -fsSk https://localhost/ready; echo
curl -fsSk https://127.0.0.1/ready > /dev/null && echo "It also answers when only its number is known, as in an office network"
headers="$(curl -sSkI -X GET https://localhost/health)"
grep -qi '^strict-transport-security' <<< "$headers" && grep -qi '^x-content-type-options: nosniff' <<< "$headers"
[ "$(curl -sSk -o /dev/null -w '%{http_code}' https://localhost/api/v1/conversations)" = 401 ] && echo "Without a sign-in nothing is shown"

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

step "Backup, check and restore into a new database"
compose exec -T backup sh -c 'python -m app.backup create --folder /backups'
folder="$(compose exec -T backup sh -c 'ls -d /backups/astrolaabh-*Z | tail -1' | tr -d '\r')"
compose exec -T db createdb -h 127.0.0.1 -U postgres -O astro_owner -T template0 astrolaabh_restored
compose exec -T backup python -m app.backup restore "$folder" --into astrolaabh_restored --files /srv/.runtime/restored
count() { compose exec -T db psql -h 127.0.0.1 -U postgres -d "$1" -Atc "select count(*) from utterances"; }
[ "$(count astrolaabh)" = "$(count astrolaabh_restored)" ] && [ "$(count astrolaabh)" -gt 0 ] && echo "The restored database holds the same $(count astrolaabh) messages"

step "A restart keeps everything"
compose restart api worker > /dev/null
for _ in $(seq 40); do curl -fsSk https://localhost/ready > /dev/null 2>&1 && break; sleep 2; done
curl -fsSk https://localhost/ready; echo
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'
echo
echo "The container setup works."
