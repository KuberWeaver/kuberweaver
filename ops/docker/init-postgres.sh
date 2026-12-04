#!/bin/sh
# Loaded once by the official PostgreSQL entrypoint into a fresh volume.
set -eu
KW_APP_PASSWORD=$(cat /run/kuberweaver/credentials/app-password)
export KW_APP_PASSWORD
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv app_password KW_APP_PASSWORD
CREATE ROLE kuberweaver LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
CREATE DATABASE kuberweaver OWNER kuberweaver;
REVOKE ALL ON DATABASE kuberweaver FROM PUBLIC;
SQL
unset KW_APP_PASSWORD
