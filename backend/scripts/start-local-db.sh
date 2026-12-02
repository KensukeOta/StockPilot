#!/usr/bin/env bash
set -euo pipefail

case "${1:-}" in
  dev) port=15432; app_env=development ;;
  test) port=15433; app_env=test ;;
  *) echo 'Usage: bash backend/scripts/start-local-db.sh dev|test'; exit 1 ;;
esac

mode=$1
name=stockpilot-db-$mode
volume=$name-data
file=backend/.env.db.$mode

if docker container inspect "$name" >/dev/null 2>&1 || docker volume inspect "$volume" >/dev/null 2>&1 || [ -e "$file" ]; then
  echo 'Existing resource found; refusing to overwrite. Inspect manually.'
  exit 1
fi

umask 077

owner=$(openssl rand -hex 24)
app=$(openssl rand -hex 24)
admin=$(openssl rand -hex 24)
db=stockpilot_$mode

cat > "$file" <<EOF
APP_ENV=$app_env
DATABASE_URL=postgresql+psycopg://stockpilot_app:$app@127.0.0.1:$port/$db
MIGRATION_DATABASE_URL=postgresql+psycopg://stockpilot_owner:$owner@127.0.0.1:$port/$db
EOF

adminfile=$(mktemp)

cleanup() {
  status=$?
  rm -f "$adminfile"

  if [ "$status" -ne 0 ]; then
    echo "Setup failed for $name; inspect its container, volume and $file before retrying." >&2
  fi
}

trap cleanup EXIT

printf 'POSTGRES_PASSWORD=%s\nPOSTGRES_DB=%s\n' "$admin" "$db" > "$adminfile"

docker volume create "$volume" >/dev/null

docker run -d \
  --name "$name" \
  --env-file "$adminfile" \
  -e TZ=UTC \
  -e PGTZ=UTC \
  -p "127.0.0.1:$port:5432" \
  -v "$volume:/var/lib/postgresql/data" \
  postgres:17

echo "Waiting for PostgreSQL initialization: $name"

ready=0

for i in $(seq 1 120); do
  if docker exec "$name" pg_isready \
    -h 127.0.0.1 \
    -p 5432 \
    -U postgres \
    -d "$db" >/dev/null 2>&1; then
    ready=1
    break
  fi

  sleep 1
done

if [ "$ready" -ne 1 ]; then
  echo "PostgreSQL readiness check timed out: $name" >&2
  exit 1
fi

echo "PostgreSQL is ready. Configuring database roles."

docker exec -i "$name" psql -X -v ON_ERROR_STOP=1 -U postgres -d "$db" <<SQL
CREATE ROLE stockpilot_owner LOGIN PASSWORD '$owner';
CREATE ROLE stockpilot_app LOGIN PASSWORD '$app';
REVOKE ALL ON DATABASE $db FROM PUBLIC;
GRANT CONNECT ON DATABASE $db TO stockpilot_owner, stockpilot_app;
ALTER SCHEMA public OWNER TO stockpilot_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO stockpilot_app;
GRANT TEMP ON DATABASE $db TO stockpilot_app;
ALTER DEFAULT PRIVILEGES FOR ROLE stockpilot_owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO stockpilot_app;
ALTER DEFAULT PRIVILEGES FOR ROLE stockpilot_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO stockpilot_app;
SQL

docker exec "$name" psql -X -U postgres -d "$db" \
  -c 'SHOW server_version' \
  -c 'SHOW server_encoding' \
  -c 'SHOW TimeZone'

echo "Created $name; credentials saved to $file (do not share)."
