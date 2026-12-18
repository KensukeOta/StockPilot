# StockPilot 認証・セッション基盤

Phase 4-C / v0.1.0（実装途中）。契約の正本は
[DB設計書](../design/database-design.md)、
[API設計書](../design/api-design.md)、
[セキュリティ設計書](../design/security-design.md)。

## DBスキーマ導入

- TBL-001 accounts、TBL-002 sessions を `app.modules.auth.models` に定義。
- SQLModel共通metadataを利用し、Alembic env.pyで対象モジュールを登録する。
- `0001_foundation` は維持し、後続revision `0002_auth` で表・制約・索引を導入する。
- アプリロールのaccounts DELETE権限は導入時に取り消す。
  セッション整理用のsessions DELETE権限は維持する。
- 既存のローカル起動・移行ロール、移行時排他、テスト環境隔離を維持する。
- IDはBIGINT IDENTITY ALWAYS。トークンの照合値は32バイトのBYTEA。
  日時はTIMESTAMPTZ。更新時点とセッション期限は認証サービスで明示指定する。
- ORMモデルはAPI出力DTOにしない。秘密値をreprから除外することだけでは
  露出防止にならない。モデルを直接ログ出力・シリアライズしない。
- readinessの期待revisionは `0002_auth`。移行前のDBはreadyにならない。
- downgradeは認証データを破棄する。既存の開発DB、運用データのあるDBでは
  検証目的のdowngradeを実行しない。

## 未実装・引き継ぎ

この差分はDB基盤のみ。アカウント運用CLI、メール・パスワードの検証、
Argon2id、トークンの発行・検証とCookie、CSRF、レート制限、セッションの
失効・整理、API-001〜003、ログ・エラー契約および並行実行検証は後続差分で実装する。
認証に依存する業務APIはまだ公開しない。公開環境を有効化しない。

## Account administration (Phase 4-C-3)

Run `python -m app.modules.auth.cli create --weak-list /path/to/list.txt`
from the backend environment with the application DB role configured.
Actions are `create`, `password`, `disable`, and `enable`. The first two
require a nonempty UTF-8 local weak-password list (one password per line).
The operator must provide an approved list with documented provenance and
license; selection remains SEC-TBD-001. Do not use a test fixture in operation.
Email and passwords are prompted interactively; passwords are not arguments.
Restrict execution and list access through OS/deployment permissions.
Changes lock the account and revoke existing sessions atomically. Re-enabling
never restores sessions. Public deployment and login remain out of scope here.
