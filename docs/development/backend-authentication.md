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

Phase 4-Cの最終検証前。認証専用ログ、入口の転送ヘッダー・サイズ制限、
整理処理の運用起動、CLI・競合・障害テストの補完は後続差分で行う。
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
never restores sessions. Public deployment remains out of scope.

## 認証API（Phase 4-C-4）

- POST /api/v1/auth/login、POST /api/v1/auth/logout、GET /api/v1/auth/session。
  Account応答は十進文字列idとemailのみ。既存エラー契約とno-storeを利用する。
- ログインは既存Redis移動窓で接続元30回/5分、正規化メール10回/5分を
  同時に判定。ハッシュ前に制限し、Redis障害時は503。
  全体2枠は専用NullPool接続のPostgreSQL advisory lock（731003101/102）を
  暫定採用。枠がなければ429、接続／解放失敗時は認証成功を返さない。
  これは同じDBに接続する実行プロセス間の制限。DB切断と計算の競合、
  実環境での負荷・多プロセス試験はSEC-TBD-004として継続確認する。
- 不存在・無効アカウントはダミーハッシュ。不一致も同一401。
  照合後、対象・旧セッションのアカウントをID昇順でロックして資格情報を再確認。
  旧セッション失効と新規セッション発行を同時にcommitし、commit後のみCookie発行。
  パラメータ再ハッシュは資格変更とは区別する。
- サーバー生成256bit乱数の正規base64url表現をCookieへ格納し、
  SHA-256ダイジェストだけをDBへ保存する。絶対12時間、無操作30分。
  session確認ではActivityヘッダーがあっても期限を更新しない。
  後続の許可済み業務ルートのみ interactive_identity を利用可能。
  認証トランザクションは業務トランザクションと分離する。
- CSRFは状態変更メソッドに対してOrigin完全一致とX-StockPilot-CSRF: 1を要求。
  CookieはローカルHTTP専用名とHTTPS用名を区別し、HttpOnly、SameSite=Lax、
  Path=/、Domainなし。Max-Ageは残り絶対期限に切り詰め、失効時に削除する。
  本番設定の起動拒否は維持する。
- 通常通信は接続元600回/分、セッション120回/分。logoutは接続元のみ。
  ローカル起動コマンドとBackend Dockerfileではproxy headersを無効にする。
  PoC・中継側の起動や信頼プロキシ設定はこのソース差分の対象外。
  信頼できる入口の設計・転送検証が終わるまで公開しない。
- cleanup_batch は失効または期限切れから29日経過した行を小分けに削除する。
  日次運用で30日以内を目標とした余裕日数であり、日次起動や監視は未実装。
  アカウント→セッション順にロック、取得後に再判定する。
