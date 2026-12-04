#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -e .env.compose ]; then echo 'Existing .env.compose; refusing overwrite'; exit 1; fi
if docker volume inspect stockpilot-dev_postgres-data >/dev/null 2>&1; then echo 'Existing database volume; refusing new credentials'; exit 1; fi
umask 077
set -C
cat > .env.compose <<EOF
POSTGRES_PASSWORD=$(openssl rand -hex 24)
DB_OWNER_PASSWORD=$(openssl rand -hex 24)
DB_APP_PASSWORD=$(openssl rand -hex 24)
REDIS_PASSWORD=$(openssl rand -hex 24)
RATE_LIMIT_HMAC_KEY=$(openssl rand -hex 32)
EOF
echo 'Created .env.compose; do not share it.'
