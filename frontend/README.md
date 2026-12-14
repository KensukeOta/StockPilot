# StockPilot Frontend

Phase 3-D の開発専用基盤。Node.js 24.23.0 / pnpm 10.34.10 を使用する。

## セットアップ

```bash
pnpm install --frozen-lockfile
cp .env.example .env.local
pnpm dev
```

初回のみ `pnpm install` でロックファイルを生成する。既存の環境変数ファイルを上書きしないこと。
バックエンドは別ターミナルで `cd backend` の後、`uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log` を実行する。
http://127.0.0.1:3000 で接続を確認する。

## 品質確認

```bash
pnpm lint
pnpm format:check
pnpm typecheck
pnpm test:coverage
pnpm build
pnpm start
```

## 制約

- 生存確認のみ固定経路で中継する。準備確認は公開しない。
- BACKEND_ORIGIN はサーバー専用。現段階では HTTP の IPv4 loopback のみ許可する。
- Docker 内部通信・認証・Cookie・CSRF・CSP・本番公開対策は後続工程で実装する。
- 本番ビルドはローカル確認用であり公開可能性を保証しない。
- Playwright は Phase 3-I で導入済み。Recharts は必要となる後続工程で導入する。
- カバレッジ強制閾値は未設定。Phase 3-JでCIを導入済み（[CI運用ガイド](../docs/development/ci.md)）。

Phase 3-Kではpnpm 10.34.10でfrozen install、lint、format、typecheck、39テスト、依存監査を確認した。ホスト全体のpnpmは変更せず、必要に応じて `npm exec --yes --package=pnpm@10.34.10 -- pnpm <command>` を使用する。Dockerイメージの再監査は #58 で管理する。
