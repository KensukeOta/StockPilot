#!/bin/bash
set -euo pipefail
case "$POSTGRES_DB" in
  stockpilot_dev|stockpilot_test) ;;
  *) echo "Unsupported database" >&2; exit 1 ;;
esac
psql -X --set=db_name="$POSTGRES_DB" -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=owner_password="$DB_OWNER_PASSWORD" --set=app_password="$DB_APP_PASSWORD" <<'SQL'
CREATE ROLE stockpilot_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE stockpilot_app LOGIN PASSWORD :'app_password';
REVOKE ALL ON DATABASE :"db_name" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db_name" TO stockpilot_owner, stockpilot_app;
ALTER SCHEMA public OWNER TO stockpilot_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO stockpilot_app;
GRANT TEMP ON DATABASE :"db_name" TO stockpilot_app;
ALTER DEFAULT PRIVILEGES FOR ROLE stockpilot_owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO stockpilot_app;
ALTER DEFAULT PRIVILEGES FOR ROLE stockpilot_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO stockpilot_app;
SQL
