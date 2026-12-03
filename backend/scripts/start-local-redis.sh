#!/usr/bin/env bash
set -euo pipefail
case "${1:-}" in
  dev) port=16379 ;;
  test) port=16380 ;;
  *) echo 'Usage: bash backend/scripts/start-local-redis.sh dev|test'; exit 1 ;;
esac
mode=$1
name=stockpilot-redis-$mode
file=backend/.env.redis.$mode
conf=backend/.env.redis.$mode.conf
if docker container inspect "$name" >/dev/null 2>&1 || [ -e "$file" ] || [ -e "$conf" ]; then
  echo 'Existing resource found; refusing to overwrite.'; exit 1
fi
umask 077
password=$(openssl rand -hex 24)
key=$(openssl rand -hex 32)
printf 'REDIS_URL=redis://default:%s@127.0.0.1:%s/0\nRATE_LIMIT_HMAC_KEY=%s\n' "$password" "$port" "$key" > "$file"
printf 'requirepass %s\nprotected-mode yes\nsave ""\nappendonly no\nmaxmemory 64mb\nmaxmemory-policy noeviction\n' "$password" > "$conf"
docker run -d --name "$name" -p "127.0.0.1:$port:6379" \
  --mount "type=bind,source=$PWD/$conf,target=/usr/local/etc/redis/redis.conf,readonly" \
  redis:7.4-alpine redis-server /usr/local/etc/redis/redis.conf
for i in $(seq 1 60); do
  if docker exec -e REDISCLI_AUTH="$password" "$name" redis-cli ping 2>/dev/null | grep -qx PONG; then
    docker exec "$name" redis-server --version
    exit 0
  fi
  sleep 1
done
echo "Redis readiness timeout; inspect $name and its configuration before retrying." >&2
exit 1
