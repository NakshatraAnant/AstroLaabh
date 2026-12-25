#!/bin/bash
# Runs once, when the database is created. The application's own login owns nothing and cannot change the schema or skip row-level security.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -v owner_password="$ASTRO_OWNER_PASSWORD" -v app_password="$ASTRO_APP_PASSWORD" --username "$POSTGRES_USER" --dbname postgres <<'SQL'
create role astro_owner login nosuperuser nocreatedb nocreaterole nobypassrls password :'owner_password';
create role astro_app login nosuperuser nocreatedb nocreaterole nobypassrls password :'app_password';
create database astrolaabh owner astro_owner encoding 'UTF8' template template0;
revoke all on database astrolaabh from public;
grant connect on database astrolaabh to astro_app;
SQL
