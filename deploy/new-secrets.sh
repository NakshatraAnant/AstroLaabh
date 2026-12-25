#!/bin/bash
# Creates the two files with random secrets that compose.yml reads. Existing files are never changed.
# Usage: ./new-secrets.sh your-domain.example admin@your-domain.example "Admin Name"
set -euo pipefail
cd "$(dirname "$0")"
domain="${1:?Give the domain name of the server, for example intelligence.example.com}"
admin="${2:?Give the email address of the first administrator}"
name="${3:-Administrator}"
for file in .env server.env database.env; do
  if [ -e "$file" ]; then echo "$file exists already, so nothing was changed." >&2; exit 1; fi
done
random() { openssl rand -base64 "$1" | tr -d '\n=+/' ; }
owner="$(random 36)"; app="$(random 36)"
umask 077
cat > .env <<END
# Read by Docker Compose itself.
ASTRO_DOMAIN=$domain
ASTRO_CONTACT=$admin
ASTRO_TLS=
ASTRO_ADMIN_EMAIL=$admin
ASTRO_ADMIN_NAME=$name
# Only used with compose.gpu.yml, between the worker and the language model.
ASTRO_LLM_API_KEY=$(random 36)
END
cat > server.env <<END
# Secrets of the server and the worker. Keep a copy in a password manager: without ASTRO_STORAGE_KEY no uploaded file can be opened again.
ASTRO_ENVIRONMENT=production
ASTRO_JWT_SECRET=$(random 60)
ASTRO_STORAGE_KEY=$(openssl rand -base64 32)
ASTRO_DATABASE_URL=postgresql+psycopg://astro_app:$app@db:5432/astrolaabh
END
cat > database.env <<END
# Only for the database, for changes to its tables and for backups. The server and the worker never see these.
POSTGRES_USER=postgres
POSTGRES_PASSWORD=$(random 36)
ASTRO_OWNER_PASSWORD=$owner
ASTRO_APP_PASSWORD=$app
ASTRO_DATABASE_OWNER_URL=postgresql+psycopg://astro_owner:$owner@db:5432/astrolaabh
END
echo "Created .env, server.env and database.env. Next: docker compose up -d --build"
