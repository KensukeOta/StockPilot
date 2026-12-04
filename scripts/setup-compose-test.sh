#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -e .env.compose.test ]; then echo 'Existing .env.compose.test; refusing overwrite'; exit 1; fi
if docker volume inspect stockpilot-test_postgres-data >/dev/null 2>&1; then echo 'Existing database volume; refusing new credentials'; exit 1; fi
umask 077
set -C
cat > .env.compose.test <<EOF
TEST_POSTGRES_PASSWORD=$(openssl rand -hex 24)
TEST_DB_OWNER_PASSWORD=$(openssl rand -hex 24)
TEST_DB_APP_PASSWORD=$(openssl rand -hex 24)
TEST_REDIS_PASSWORD=$(openssl rand -hex 24)
TEST_RATE_LIMIT_HMAC_KEY=$(openssl rand -hex 32)
EOF
echo 'Created .env.compose.test; do not share it.'
