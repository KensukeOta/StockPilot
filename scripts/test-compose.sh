#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

# Prevent inherited Compose settings and credentials from
# overriding the dedicated test environment.
unset COMPOSE_FILE
unset COMPOSE_PROJECT_NAME
unset COMPOSE_PROFILES
unset COMPOSE_ENV_FILES
unset COMPOSE_REMOVE_ORPHANS
unset COMPOSE_IGNORE_ORPHANS

unset TEST_POSTGRES_PASSWORD
unset TEST_DB_OWNER_PASSWORD
unset TEST_DB_APP_PASSWORD
unset TEST_REDIS_PASSWORD
unset TEST_RATE_LIMIT_HMAC_KEY

usage() {
  cat <<'EOF'
Usage: bash scripts/test-compose.sh COMMAND

Commands:
  build        Build dedicated test images
  up           Start services and apply migrations
  stop         Stop services without deleting data
  integration  Run PostgreSQL and Redis integration tests
  e2e          Run Playwright E2E tests
  coverage     Run full backend coverage
EOF
}

compose() {
  docker compose \
    --project-name stockpilot-test \
    --env-file "$ROOT_DIR/.env.compose.test" \
    --file "$ROOT_DIR/compose.test.yaml" \
    "$@"
}

require_environment() {
  if [ ! -f "$ROOT_DIR/.env.compose.test" ]; then
    echo "Missing .env.compose.test" >&2
    echo "Run: bash scripts/setup-compose-test.sh" >&2
    exit 1
  fi

  if [ ! -f "$ROOT_DIR/compose.test.yaml" ]; then
    echo "Missing compose.test.yaml" >&2
    exit 1
  fi

  docker info >/dev/null

  compose \
    --profile migration \
    --profile ml \
    --profile e2e \
    config --quiet
}

start_services() {
  compose up \
    --detach \
    --no-build \
    --wait \
    --wait-timeout 180 \
    db-test redis-test

  compose --profile migration run \
    --rm \
    --no-deps \
    migrate

  compose up \
    --detach \
    --no-build \
    --wait \
    --wait-timeout 180 \
    api web

  compose exec -T api python -c '
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


opener = urllib.request.build_opener(NoRedirect())

for path in ("/", "/api/v1/health/live"):
    url = "http://web:3000" + path

    try:
        with opener.open(url, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError(
                    f"Unexpected HTTP status: {response.status}"
                )
            response.read()
            print(f"Frontend readiness: {path} -> HTTP 200")
    except (OSError, RuntimeError) as exc:
        raise SystemExit(
            f"Frontend readiness failed: {path}: {type(exc).__name__}"
        ) from None

print("Test frontend is ready")
'
}

run_integration() {
  start_services

  compose exec -T \
    -e STOCKPILOT_DB_TEST=1 \
    -e STOCKPILOT_REDIS_TEST=1 \
    api \
    uv run --locked pytest \
    -m integration \
    -vv \
    -W error
}

run_e2e() {
  start_services

  compose --profile e2e run \
    --rm \
    --no-deps \
    e2e
}

run_coverage() {
  start_services

  compose exec -T \
    -e STOCKPILOT_DB_TEST=1 \
    -e STOCKPILOT_REDIS_TEST=1 \
    api \
    uv run --locked pytest \
    --cov=app \
    --cov-branch \
    --cov-report=term-missing \
    -vv \
    -W error
}

if [ "$#" -ne 1 ]; then
  usage >&2
  exit 2
fi

case "$1" in
  help|-h|--help)
    usage
    exit 0
    ;;
  build|up|stop|integration|e2e|coverage)
    ;;
  *)
    usage >&2
    exit 2
    ;;
esac

require_environment

case "$1" in
  build)
    compose build db-test
    compose build api
    compose build web
    compose --profile ml build worker
    compose --profile e2e build e2e
    ;;
  up)
    start_services
    ;;
  stop)
    compose \
      --profile migration \
      --profile ml \
      --profile e2e \
      stop
    ;;
  integration)
    run_integration
    ;;
  e2e)
    run_e2e
    ;;
  coverage)
    run_coverage
    ;;
esac
