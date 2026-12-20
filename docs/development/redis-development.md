# Redis開発環境構築手順

Phase 3-F。ローカル専用。Redis 7.4 Alpine、開発16379・テスト16380、loopback限定。環境別パスワードと32バイトHMAC鍵を生成する。設定ファイルはGit管理外。永続化なし、64MB、noeviction。再起動で制限履歴は消えるため公開運用不可。

リポジトリルートで実行する。

```bash
docker pull redis:7.4-alpine
bash backend/scripts/start-local-redis.sh dev
bash backend/scripts/start-local-redis.sh test
```

既存資源は上書きしない。停止・再開は `docker stop` / `docker start` とコンテナ名 stockpilot-redis-dev / stockpilot-redis-test を使用する。設定ファイルは保持する。失敗時は対象資源を確認してから復旧する。

backendディレクトリで開発サーバーを起動する。

```bash
(
  set -e
  set -a
  source .env.db.dev
  source .env.redis.dev
  set +a
  uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
)
```

DB・Redis・HMAC設定が正常ならready 200、欠落・接続障害なら503。liveは独立。Next.jsはliveのみ中継する。

実サービス試験はbackendで実行する。

```bash
(
  set -e
  set -a
  source .env.db.test
  source .env.redis.test
  set +a
  STOCKPILOT_DB_TEST=1 STOCKPILOT_REDIS_TEST=1 uv run --locked pytest --cov=app --cov-report=term-missing
)
```

移動窓はRedis TIME、Sorted Set、Luaで複数条件を一括判定する。許可時のみ記録しTTLを更新する。主体はHMAC化し、scopeは用途・固定ポリシーごとに分離する。429相当の判定にはRetry-After秒数、障害には503相当を返す。HTTPへの適用は後続工程。並行実行lease、所有者照合、障害回収、入口の信頼境界、公開TLS、Redis再起動時の安全性、クラスタ互換性、無料枠は未検証。ローカル単一Redis用の技術基盤であり、業務APIへの適用前に設計と照合する。
