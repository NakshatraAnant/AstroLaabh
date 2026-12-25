#!/bin/bash
# Goes back to a backup. It is restored into a new database first, and only a complete one takes over.
# The database that was in use is kept under another name, and stored files are only added, never overwritten.
#   ./recover.sh                                shows the backups
#   ./recover.sh astrolaabh-20261225-020000Z    goes back to this one
# For the test server, put COMPOSE_FILE=compose.yml:compose.testing.yml in front.
set -euo pipefail
cd "$(dirname "$0")"
backup="${1:-}"
if [ -z "$backup" ]; then
  docker compose exec -T backup ls -1 /backups
  echo "Choose one: ./recover.sh <name>"
  exit 0
fi
[[ "$backup" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "Give only the name of the backup, without a folder." >&2; exit 2; }
sql() { docker compose exec -T db psql -h 127.0.0.1 -U postgres -v ON_ERROR_STOP=1 -qAtc "$1" > /dev/null; }
stamp="$(date -u +%Y%m%d_%H%M%S)"
fresh="restored_$stamp"

echo "1 of 4  Checking the backup and restoring it into a new database"
docker compose exec -T db createdb -h 127.0.0.1 -U postgres -O astro_owner -T template0 "$fresh"
docker compose exec -T backup python -m app.backup restore "/backups/$backup" --into "$fresh" --files "/srv/.runtime/$fresh"

echo "2 of 4  Stopping the server. The app now says that it cannot be reached"
docker compose stop api worker

echo "3 of 4  Switching over"
sql "select pg_terminate_backend(pid) from pg_stat_activity where datname = 'astrolaabh'"
sql "alter database astrolaabh rename to before_$stamp"
sql "alter database $fresh rename to astrolaabh"
sql "revoke all on database astrolaabh from public"
sql "grant connect on database astrolaabh to astro_app"
docker compose run --rm --no-deps -T api python - "/srv/.runtime/$fresh" /data/files <<'PY'
import shutil
import sys
from pathlib import Path

source, target, added = Path(sys.argv[1]), Path(sys.argv[2]), 0
for path in [p for p in source.rglob("*") if p.is_file()]:
    place = target / path.relative_to(source)
    if not place.exists():
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, place)
        added += 1
shutil.rmtree(source)
print(f"        {added} stored files were missing and are back")
PY

echo "4 of 4  Bringing the tables up to date and starting"
docker compose up -d --wait --wait-timeout 1500
echo
echo "The server works with the backup $backup. Check it in the app. When everything is right, delete the earlier database:"
echo "docker compose exec db dropdb -h 127.0.0.1 -U postgres before_$stamp"
