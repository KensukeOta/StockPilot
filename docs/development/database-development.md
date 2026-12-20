# PostgreSQL 開発基盤

Phase 3-E。ローカル専用。開発用15432、テスト用15433、別コンテナ・別ボリューム。PostgreSQL 17、UTF8、UTC。接続先は127.0.0.1に限定。業務テーブルなし。

## 初期化

リポジトリルートで `bash backend/scripts/start-local-db.sh dev` および `bash backend/scripts/start-local-db.sh test` を実行。生成される backend/.env.db.dev と backend/.env.db.test は秘密情報を含むためGit登録禁止。既存コンテナがあれば再作成せず停止する。

## マイグレーションとテスト

backendで `uv lock --python 3.12.16`、`uv sync --locked --python 3.12.16` を実行。

```bash
( set -a; source .env.db.dev; set +a; uv run --locked alembic upgrade head )
( set -a; source .env.db.test; set +a; uv run --locked alembic upgrade head; uv run --locked alembic downgrade base; uv run --locked alembic upgrade head; STOCKPILOT_DB_TEST=1 uv run --locked pytest --cov=app --cov-report=term-missing )
```

通常のpytestでは実DBテストをスキップする。実DBテストはテスト専用URLのみ許可。アプリ起動時の自動migrationは禁止。初期リビジョンは空であり業務スキーマの完成を意味しない。

## 起動

```bash
( set -a; source .env.db.dev; set +a; uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers )
```

liveは200、readyはRedis未実装のため503。DB部分はdatabase_readyで別途確認する。停止・再起動は `docker stop stockpilot-db-dev`、`docker start stockpilot-db-dev`。テスト用も同様。ボリューム削除禁止。

## 設計と未検証事項

通常pool 3+2、待ち3秒、接続5秒、lock待ち3秒。専用接続はNullPoolで物理接続を閉じる。セッションロックはfinally解除、失敗時invalidate。専用接続の同時数制限、公開DBのTLS・権限・接続上限、CSV失敗記録との統合は後続工程。実DB検証結果はPRで記録する。生成ファイルにはアプリ・移行用資格情報が保存される。公開利用禁止。
