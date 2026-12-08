#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 \
  -v app_password="$APP_DB_PASSWORD" \
  -U "$POSTGRES_USER" \
  -d "$POSTGRES_DB" <<'SQL'
CREATE ROLE acme_app LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
GRANT CONNECT ON DATABASE acme TO acme_app;
GRANT USAGE ON SCHEMA public TO acme_app;
GRANT SELECT ON employees, leave_types, leave_balances, leave_requests, policy_sections TO acme_app;
GRANT SELECT, INSERT, UPDATE ON sessions TO acme_app;
GRANT USAGE, SELECT ON SEQUENCE sessions_id_seq TO acme_app;
SQL
