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
- Phase 4-Cでのreadinessの期待revisionは `0002_auth`。現在の期待revisionは
  共通基盤ガイドを参照する。移行前のDBはreadyにならない。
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

## 認証セキュリティ強化（Phase 4-C-5）

- SEC-020：既存のHTTPログに加え、login / logout / session、CSRF拒否、
  制限超過、運用CLI操作、セッション整理の構造化イベントを記録する。
  固定イベント名、日時、処理時間、結果、HTTP状態（CLIはnull）、
  リクエストまたは操作ID、必要時の内部アカウントIDのみ。
  メール、入力値、Cookie、トークン、ダイジェスト、例外詳細を記録しない。
  ログの集約・保持期間・監視・アクセス制限は運用環境で別途確定する。
- ログイン・ログアウトの本文に8KiBのローカル暫定上限を採用する。
  CSRF検証後、JSON解析前に宣言長と実受信長を検証し、超過は既存413
  FILE_TOO_LARGE。ログインは単一のContent-Type application/jsonを必須とし、
  メディア型の大文字小文字およびパラメータ付き表記を許容する。
  欠落・重複・非対応形式は415 UNSUPPORTED_MEDIA_TYPE。ログアウトは
  本文なしの契約を維持する。CSVの6MiB入口上限とは別であり、他APIに適用しない。
  上流サーバーでの接続数・ヘッダーサイズ・低速通信制限は未確定。
- SEC-014/015：Next.jsに固定パス3件の中継を追加する。Cookie、Origin、
  CSRF、Content-Typeをそのまま転送し、成功時のCookieと429の
  Retry-Afterを返す。キャッシュ・リダイレクト・任意URL転送を禁止。
  中継でも本文を8KiBまでに制限する。上流通信は固定のローカルHTTPのみ。
  外部提供のForwarded / X-Forwarded-For / Hostは上流へ転送しない。
  Backend・PoCともUvicornのproxy headers / access logを無効化。
  中継利用時の接続元制限は中継プロセス単位で共有される。
  信頼済み入口から利用者の接続元を識別する方式、Host許可値、
  TLS・入口負荷制限はSEC-TBD-002/004として公開前に検証する。
  本番起動拒否は維持する。ローカル確認用の応答契約であり公開承認ではない。
- 認証CLIはテスト用の合成リストのみで検証する。本番用リストの
  配布元・ライセンス・内容の承認（SEC-TBD-001）は引き続き必要。
  15文字以上の要件は維持し、Argon2idの実測・プロセス間競合と切断時の
  枠回収検証も別途実施する。

### セッション整理

認可された運用担当者が、接続先と実行ロールを確認した環境で実行する。

```bash
# Backend環境（実行ロールのDB接続設定が必要）
python -m app.modules.auth.cleanup_cli
```

1回100件、最大100バッチ。各バッチは別トランザクションでcommitし、
対象が0件のバッチで終了する。枠上限やDB障害時は非ゼロ終了し、
既にcommitされた削除は保持される。競合により対象が残る可能性があるため、
再実行可能な日次ジョブとして扱う。運用スケジューラ側で多重起動を避け、
終了コードと残存件数を監視し、失敗時は再実行する。
日次起動の配置先選定・監視設定は未実施。30日以内の削除を保証するには
運用開始後に件数・処理時間・失敗時の再実行を検証する必要がある。

## Phase 4-C-6 最終検証の追加項目

- 弱いパスワードリストの読み込みを最大16MiBに制限し、空白のみの
  リスト・不正UTF-8を拒否する。個々の有効な行の前後空白は保持する。
  リスト選定は別途承認が必要であり、件数だけでは十分性を証明しない。
  外部リストの候補は配布元・対象ファイルの由来・利用条件・固定版・
  SHA-256を確認する。リスト本体はリポジトリやログに含めない。
- アカウントCLIのArgon2idハッシュ生成エラーは固定メッセージで終了する。
- 認証中継はログイン・ログアウトの成功時に、想定したセッションCookieが
  1個あることを検証する。欠落・複数・別名の場合は503とし転送しない。
  Cookie属性と値の発行責任は引き続きBackendにある。
- PostgreSQL統合テストに別プロセスでの同時ハッシュ枠取得・解放、
  別スレッドでの照合中のアカウント無効化、
  Compose Web→Backend経由のログイン・Cookieローテーション・
  旧Cookie拒否・ログアウトを追加する。
  Compose試験では合成アカウントを用い、終了時に無効化する。

### 残存リスク（本番公開前に対応）

| 設計課題 | 残存事項 |
|---|---|
| SEC-TBD-001 / FR-TBD-002 | 実測結果と弱いパスワードリストの承認・更新手順 |
| SEC-TBD-002 | TLS、信頼済みプロキシ、Host制限、実利用者の接続元識別 |
| SEC-TBD-004 / FR-TBD-004 | DB切断中のハッシュ枠回収、実負荷・複数プロセスでの運用検証、入口制限 |
| SEC-TBD-006 | セッション整理の日次スケジュール、ログ保持・監視・権限 |
| SEC-TBD-009 | 後続APIへの認証・認可・例外契約の適用と検証 |

不正JSONや入力モデルの検証で拒否される要求はログイン関数内の
接続元制限に到達しない。本文サイズ制限はあるが、すべての入口通信を
制限するものではない。低速通信・接続数制限を含め、公開前に独立した
入口制限を実装・検証する。開発用の起動拒否・接続元の制約は維持する。
別プロセス枠の検証は正常なDB接続での取得・拒否・解放に限定し、
DB障害時や全負荷条件の安全性を証明するものではない。

## Phase 4-C-6-2 性能測定・拒否リスト検証結果

検証日：2026-12-21

### Argon2id設定

SEC-005に基づき、開発段階では以下の設定を維持する。

| 項目 | 採用値 |
|---|---|
| アルゴリズム | Argon2id |
| memory_cost | 19456 KiB |
| time_cost | 2 |
| parallelism | 1 |
| hash_len | 32 bytes |
| salt_len | 16 bytes |
| ログイン同時ハッシュ枠 | 2 |

OWASPの最低推奨構成と一致する。

### 性能測定結果

Intel Macおよび同一ホスト上のLinux Docker環境で測定した。
Python 3.12.16、x86_64、認識CPU数8。
測定には実際の利用者資格情報ではなく合成データを使用した。

| 測定項目 | macOS平均(ms) | macOS P95(ms) | Linux平均(ms) | Linux P95(ms) |
|---|---:|---:|---:|---:|
| ハッシュ生成 | 22.38 | 22.86 | 25.21 | 25.83 |
| 正常照合 | 22.61 | 23.18 | 25.12 | 25.66 |
| 不一致照合 | 23.36 | 25.71 | 25.36 | 26.23 |
| ダミー照合 | 23.25 | 24.36 | 26.32 | 30.19 |
| 2並行・処理単位 | 24.50 | 29.70 | 27.46 | 26.80 |
| 2並行・組単位 | 24.82 | 29.98 | 27.90 | 27.03 |

単独測定は各20回、2並行測定は20組40回。
暫定性能評価基準であるP95 250ms以下を全項目で満たした。

Linux Dockerでは2並行時の最大処理時間は52.31ms、
組単位の最大処理時間は53.37msだった。

本測定はハッシュ処理単体の性能測定であり、
認証API全体の応答時間、実負荷時の可用性、
タイミング攻撃耐性を保証するものではない。
本番環境確定後に設定強化を含めて再評価する。

### 開発用パスワード拒否リスト

| 項目 | 内容 |
|---|---|
| 配布元 | SecLists |
| ファイル | xato-net-10-million-passwords-100000.txt |
| 固定コミット | 3b393777c83b410f997f1d8033b66a96716566e9 |
| リポジトリライセンス | MIT |
| 元データ作者 | Mark Burnett (XATO) |
| 元データ公開方針 | 作者によるパブリックドメイン公開 |
| ファイルサイズ | 781879 bytes |
| 入力行数 | 100000 |
| 正規化・重複除外後 | 96517 |
| 現行の長さ・バイト数制限を満たす登録値 | 70 |

SHA-256:

```text
1472aafa2561df5e3293aee252aee3ca660c12b399a283cf808bb01b39be388b
```

配布元:

- https://github.com/danielmiessler/SecLists
- https://github.com/danielmiessler/SecLists/blob/3b393777c83b410f997f1d8033b66a96716566e9/LICENSE
- https://medium.com/xato-security/today-i-am-releasing-ten-million-passwords-b6278bbe7495

### 拒否リスト検証結果

- ファイルサイズ・UTF-8検証：PASS
- StockPilotによる読み込み：PASS
- 長さ要件を満たす登録パスワードの拒否：PASS
- 未登録の合成ランダムパスワード受入：PASS
- 保存ファイルのSHA-256照合：PASS
- 保存ファイルのアクセス権限0600確認：PASS

本体はGitリポジトリ外に保管する。
外部サービスへ実際のパスワードを送信しない。

### 管理・更新手順

1. 配布元・データの由来・ライセンスを確認する。
2. 取得対象のGitコミットを固定する。
3. リスト、LICENSE、取得情報を専用ディレクトリへ保存する。
4. SHA-256を記録する。
5. UTF-8、サイズ、登録件数を検証する。
6. StockPilotの拒否判定を合成データで検証する。
7. 承認後に運用CLIの --weak-list で指定する。
8. 更新時は旧版を上書きせず、新版を別ディレクトリで検証する。

SHA-256照合は保存ファイルの整合性確認であり、
配布元の真正性を独立に証明するものではない。

### 残存課題

取得した96517件のうち、現行の長さ・バイト数制限を
満たす登録値は70件だった。

本リストは開発段階の初期拒否リストとして採用するが、
本番用拒否リストとしての十分性は未確認である。

SEC-TBD-001 / FR-TBD-002については以下を継続管理する。

- 長い漏えいパスワードを含む拒否リストの再評価
- 本番向けリストの内容・ライセンス・更新運用の承認
- 本番負荷条件でのArgon2idパラメータ再評価

### 参照資料

- OWASP Password Storage Cheat Sheet
  https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- NIST SP 800-63B-4
  https://pages.nist.gov/800-63-4/sp800-63b/authenticators/
