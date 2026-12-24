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
