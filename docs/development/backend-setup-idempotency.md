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
