# 初期設定・冪等性管理 開発ガイド

Phase 4-D / v0.1.0。対象 FR-005〜006、API-004〜005・053、
TBL-003・015、BL-001〜002。業務仕様の正本は要件定義書・基本設計書。

## Step 4-D-3 DB基盤

- `0003_setup_operations` は `0002_auth` の後続。既存revisionを変更しない。
- `store_settings` は固定ID 1、IDENTITYなし。migrationで未設定行を作成する。
  初期versionは1。設定状態は保存しない。
- `operations` はBIGINT IDENTITY ALWAYS、UUID操作キー、32バイトのSHA-256
  指紋、アカウント単位の一意制約を持つ。
- 所有セッションIDはFKを持たない不変識別子。セッション整理時も保持する。
- 操作種別は許可リスト方式。今回は `setup.set_start_date` のみ導入し、
  他の操作種別は実装時にmigrationとモデルを同時に拡張する。
- pendingは結果・確定日時なし、success/failedは両方必須。
  確定結果のJSONBには整数HTTP状態とオブジェクトbodyを保持する。
  成功は2xx、失敗は4xx/5xx。内部情報を保存しない規則、終端状態の
  不変性、レスポンス再送、原子性は後続サービスで実装・検証する。
- DDLは日付・日時の有限性、確定日時の順序、必須項目・外部キーを検証する。
- アプリロールは店舗設定のINSERT/DELETE不可、更新は開始日・更新者・
  更新日時・versionのみ。操作行のDELETE不可、更新はstatus・result_data・
  finished_atのみ。所有者・キー・指紋・作成日時の変更を許可しない。
- readinessは `0003_setup_operations` の単一headを要求する。
- マイグレーションはownerロールで実行。通常実行時にDDLを生成しない。
  downgradeは新規2表を破棄するため、破棄可能なテストDB以外で実行しない。

## 後続工程

Step 4-D-3はDB基盤のみ。初期設定API、冪等性サービス、ロック連携、
API設計書の変更可否項目の補完、認証・CSRF・API中継は後続Stepの対象。

商品・在庫・販売テーブルは既存のDDL導入順序を維持する。
未導入テーブルを取得失敗と混同せず、実データによるFR-005/006の
受入条件はPhase 4-F以降で完成させる。

## Step 4-D-4 冪等性共通サービス

`app.modules.operations.service` の公開関数は以下。

- `parse_request_key(values)`：Idempotency-Keyの全ヘッダー値を渡す。
  単一のハイフン付きUUIDのみ許可（大文字は正規化）。欠落・重複・
  不正形式は422 VALIDATION_ERROR。
- `request_fingerprint`：版付きの正規JSON（操作種別・対象・正規化入力・
  期待version）をSHA-256化。入力は業務DTOで型検証・正規化したJSONのみ。
  生HTTP本文、秘密、セッショントークンを渡さない。
- `execute_operation`：認証済みIdentityとUUID、操作種別、対象、入力、
  期待版、業務コールバックを渡す。コールバックには同一Sessionと予約済み
  operation IDを渡す。外部通信・commit・rollback・別接続での書込みは禁止。
  成功DTO（2xx・JSON object）のみ返す。request_idは保存しない。
- `lookup_operation`：認証済み作成セッションの結果のみ取得。存在しない行・
  別セッションは404、失効・期限切れは401。読取スナップショットを使用し、
  セッションのidle期限は延長しない。APIの公開DTO化は4-D-5。

操作鍵はアカウントIDとUUIDから生成した2個のsigned int32。PostgreSQLの
2引数advisory lock空間を使い既存の1引数鍵と分離する。衝突は余分な排他のみ。
専用NullPool接続でsession-levelのtry lockを取得し、同じ接続・同じ物理
トランザクションで認証状態再確認（account→sessionの共有行ロック）、
所有権確認、予約、業務更新、結果保存を実行する。
業務コールバックはこの順序の後に必要な業務ロックを取得する。
外部トランザクションを唯一のcommit境界とし、終端済み行は更新しない。
finallyでrollback/鍵解放し、問題時は接続を無効化する。物理接続を再利用しない。

- 同一セッション・同一内容・確定済み：保存結果を返す。現在の期待版や
  業務期限はコールバック内で検証するため再送には適用しない。
- 異なる内容は409、別セッションは404（指紋照合より先に検証）。
- 鍵取得不可・既存pendingは503 RESULT_UNKNOWN。同一キーで再照会・再試行。
  並行中の未commit行は照会で見えず404の場合がある。404を成功とみなさない。
- 通常処理の失敗は予約と業務更新ごとrollback。DBエラーのうちcommit開始前は
  SERVICE_UNAVAILABLE、commit開始後の例外は保守的にRESULT_UNKNOWN。
  業務競合・DB障害ともこの段階で自動再試行しない。
- 成功結果の再送・失敗結果の再送はHTTP状態と公開bodyのみ。
  HTTP層では新しいrequest_idを使用する。確定失敗の保存はCSV工程に延期する。
- commit応答喪失テストはPythonで例外を注入する模擬検証であり、
  実ネットワーク切断の保証ではない。

本StepではAPIルートを追加しない。呼出元の認証・CSRF・入力検証、店舗設定鍵、
後続業務ロック、セッション切断等の実機障害検証は4-D-5以降の責務。
通常処理以外（CSVの失敗結果保存）の複数transaction接続管理は4-Jで実装する。

## Step 4-D-5 初期設定・操作結果API

- API-004 GET `/api/v1/setup` は店舗設定と業務件数を同じ
  REPEATABLE READ読取スナップショットで取得する。
- API-005 PUT `/api/v1/setup` は明示的な `expected_version`（未設定時null）
  と厳密なJST業務日入力、Idempotency-Keyが必須。内部初期版1は公開せず、
  初回成功後の公開版は "2"。各成功更新は版を1加算する。
  版不一致409、既存初期在庫・販売あり409、未来日422。
- FR-005/006が要求する開始日の変更可否を `can_change_start_date` として
  Setup DTOへ補完する。未設定でも変更可能ならtrue。Issue #33の
  API-TBD-009との関連を記録する。全関連TBDの完了は意味しない。
- 操作鍵・認証主体行の後、固定の単一bigintトランザクションadvisory lock
  `731003201` → 店舗設定行の順に取得する。商品新規・停止・初期在庫・
  CSV確定等もこの共通鍵・順序を使用すること。設定更新と操作成功結果は
  同一commit。再送時は現在の設定・期待版を再検証しない。
- API-053 GET `/api/v1/operations/{request_key}` は保存結果を公開DTOに
  変換する。pendingはhttp_status/resultともnull。不存在・別セッション404。
  照会はActivityヘッダーが指定されてもidle延長しない。現段階では
  成功DTOはSetupのみ、将来の失敗保存は未実装（既存failed行は許可済み
  エラーコードのみ公開）。操作種別追加時は応答DTOの分岐も拡張する。
- GET/PUT setupは明示的利用者操作ヘッダーがある場合だけidle延長対象。
  PUTは既存CSRF、JSON Content-Type、8192バイト本文制限を適用する。
- Next.js同一オリジン中継は固定経路、UUID検証、送受信ヘッダー許可リスト、
  no-storeを適用する。操作結果照会のActivityは転送しない。
  PUT送信開始後の応答喪失・不正応答はRESULT_UNKNOWNとして扱い、
  新しい操作キーで自動再実行しない。

### 段階導入上の制約

`business_facts` はrevision 0003かつproducts/inventories/salesが
すべて未導入であることをSQLで確認した場合のみ、0件を返す。
不明なrevision、予期しないテーブル、クエリ失敗、設定行欠落は
SERVICE_UNAVAILABLE。未実装のテーブルを取得失敗として握り潰さない。

Phase 4-Eのmigration追加時にrevision明示許可を更新すること。
Phase 4-F以降で商品集計、Phase 4-G/Iで初期在庫・販売存在判定を
実データに接続し、同じ店舗設定鍵で競合を検証する。
取消済み販売行と数量0の在庫行も存在として扱う。
純粋状態判定はそれらを想定したテストを追加するが、
実テーブルによるFR-005/006受入は後続工程に残る。

実DB統合テストは明示的なテストDB opt-inと名前検証を要求する。
未設定のテスト店舗でのみ実行し、終了時に元の設定行へ復元する。
アカウント・操作履歴は合成データとして保持し、アカウント無効化、
セッション削除を行う。開発・本番データへの適用やテストDBの
並行利用は前提としない。テスト中断で復元できなかった場合は、
次回のテストを停止し、隔離されたテストDBを確認してから再実行する。


## Step 4-D-6 最終レビュー補正

- API-005のOpenAPIに必須のIdempotency-Key（UUID）を明示する。
  実行時は引き続き全ヘッダー値を検証し、重複を許容しない。
- Next.js中継はHTTP状態・Content-Typeに加え、Phase 4-Dの公開DTOの
  構造、照会キー一致、問題応答の基本構造・request_id一致を検証する。
  不正な応答は更新でRESULT_UNKNOWN、読取でSERVICE_UNAVAILABLEとする。
  後続工程で操作種別を追加する際は中継側の成功DTO判定も拡張する。
- HTTP統合テストはサーバー側のログアウト後に旧Cookieを再提示し、
  操作結果照会と同一キー再送が拒否されることも確認する。

確定結果の終端状態への遷移・不変性は共通サービスの更新経路で保証する。
DBのカラム権限・CHECKは所有者や行内整合性を保護するが、任意のSQLを
発行できるアプリロールに対して終端済み結果の更新を全面禁止するものではない。
