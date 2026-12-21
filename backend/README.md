# StockPilot Backend

Phase 3-Fの開発基盤。DB接続・Alembic・Redis基盤を追加。Phase 4-Cで認証APIを追加（最終検証前）。業務APIは未実装です。公開運用は禁止です。

## セットアップ

リポジトリルートから `cd backend` を実行します。

```bash
uv lock --python 3.12.16
uv sync --locked --python 3.12.16
```

初回のみロックを生成し、以降は `uv sync --locked --python 3.12.16` を使用します。
設定が必要な場合は `.env.example` を `.env` にコピーします。既存の `.env` は上書きしないでください。OS環境変数が優先されます。ルートの `.env` は自動読込しません。

## 起動

```bash
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

別ターミナルで確認します。

```bash
curl -i http://127.0.0.1:8000/api/v1/health/live
curl -i http://127.0.0.1:8000/api/v1/health/ready
```

liveは200、readyはDB・Redis・HMAC設定が正常なら200、それ以外は503です。readinessとOpenAPIの公開経路制限も後続工程で整備します。

## 品質確認

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest --cov=app --cov-report=term-missing
```

Phase 3-JでCIと依存関係監査を実施しました。カバレッジの強制閾値は未設定です。CIの詳細は[CI運用ガイド](../docs/development/ci.md)を参照してください。


DB構築・操作手順は [database-development.md](../docs/development/database-development.md) を参照。

Redis構築・操作手順は [redis-development.md](../docs/development/redis-development.md) を参照。
