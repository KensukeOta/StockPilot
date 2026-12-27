# StockPilot API設計書

## 1. ドキュメント情報

| 項目         | 内容                       |
| ------------ | -------------------------- |
| バージョン   | 1.2                        |
| 作成・更新日 | 2026-12-25                 |
| 対象         | Phase 2-D / v0.1.0・v1.0.0 |

### 1.1 参照資料

- [project-proposal.md](../planning/project-proposal.md) v1.2
- [business-requirements.md](../requirements/business-requirements.md) v1.2
- [business-flow.md](../requirements/business-flow.md) v1.2
- [functional-requirements.md](../requirements/functional-requirements.md) v1.1
- [non-functional-requirements.md](../requirements/non-functional-requirements.md) v1.0
- [traceability-matrix.md](../requirements/traceability-matrix.md) v1.1
- [system-design.md](./system-design.md) v1.1
- [screen-design.md](./screen-design.md) v1.1
- [database-design.md](./database-design.md) v1.1

## 2. 本書の目的

画面とバックエンドの論理契約を定義する。実装・OpenAPI生成・性能実測は後続工程。要件を優先し、矛盾は第17章で管理する。

## 3. API設計方針

REST/JSON、FastAPIのアプリケーションサービスが業務処理とトランザクションを所有する。ブラウザからDB・推論へ直接アクセスしない。URLは `/api/v1` 配下、複数形、snake_case JSON、ケバブケースURL。v1はAPI契約版であり製品リリースとは別。破壊的変更は新契約版を検討する。

## 4. 共通API仕様

成功は単体JSONまたはページオブジェクト。204は本文なし。Content-Type application/json、CSV例外あり。認証済み応答は Cache-Control: no-store。X-Request-IDを応答に付与。ID・version・集計整数は十進文字列で統一しJS精度を保つ。個別数量・単価・登録金額はJSON整数（DB上限内）、予測値は有限JSON number。日付YYYY-MM-DD、日時RFC3339 UTC、業務日JST。nullは不明・未設定、0とは区別。未知の入力フィールド拒否。

### 4.1 共通型

id/versionは正のBIGINT範囲の十進文字列。dateは実在日付、datetimeはUTC。intは厳密な整数（boolean不可）。`?` は省略可、`|null` は明示null可。Page<T> = {items:T[], page:int, page_size:int, total:int}。VersionRef = {id:id, version:version}。一覧と詳細は同じ型を基本とし、履歴配列は詳細のみ、必要に応じ独立ページ化する。

## 5. エンドポイント一覧

| ID      | Method | Path                                            | 名称                 | FR                     | 画面                               | リリース |
| ------- | ------ | ----------------------------------------------- | -------------------- | ---------------------- | ---------------------------------- | -------- |
| API-001 | POST   | `/auth/login`                                   | ログイン             | FR-001                 | SCR-001                            | v0.1.0   |
| API-002 | POST   | `/auth/logout`                                  | ログアウト           | FR-002                 | SCR-001                            | v0.1.0   |
| API-003 | GET    | `/auth/session`                                 | 認証状態             | FR-003, FR-004         | SCR-001                            | v0.1.0   |
| API-004 | GET    | `/setup`                                        | 初期設定状態         | FR-006                 | SCR-002                            | v0.1.0   |
| API-005 | PUT    | `/setup`                                        | 店舗開始日設定       | FR-005                 | SCR-002                            | v0.1.0   |
| API-006 | GET    | `/categories`                                   | カテゴリ一覧         | FR-008                 | SCR-003                            | v0.1.0   |
| API-007 | POST   | `/categories`                                   | カテゴリ登録         | FR-007                 | SCR-003                            | v0.1.0   |
| API-008 | PATCH  | `/categories/{category_id}`                     | カテゴリ変更         | FR-009                 | SCR-003                            | v0.1.0   |
| API-009 | GET    | `/products`                                     | 商品一覧・検索       | FR-011, FR-015         | SCR-004                            | v0.1.0   |
| API-010 | POST   | `/products`                                     | 商品登録             | FR-010                 | SCR-006                            | v0.1.0   |
| API-011 | GET    | `/products/{product_id}`                        | 商品詳細             | FR-012                 | SCR-005, SCR-007                   | v0.1.0   |
| API-012 | PATCH  | `/products/{product_id}`                        | 商品変更             | FR-013                 | SCR-007                            | v0.1.0   |
| API-013 | POST   | `/products/{product_id}/discontinue`            | 商品取扱停止         | FR-014                 | SCR-005                            | v0.1.0   |
| API-014 | GET    | `/inventory`                                    | 現在庫一覧           | FR-016, FR-022         | SCR-008                            | v0.1.0   |
| API-015 | GET    | `/inventory/{product_id}`                       | 現在庫詳細           | FR-017                 | SCR-009, SCR-010, SCR-011, SCR-012 | v0.1.0   |
| API-016 | POST   | `/inventory/{product_id}/initialize`            | 初期在庫登録         | FR-018                 | SCR-010                            | v0.1.0   |
| API-017 | POST   | `/inventory/{product_id}/receipts`              | 入荷実績登録         | FR-019, FR-038         | SCR-011                            | v0.1.0   |
| API-018 | POST   | `/inventory/{product_id}/adjustments`           | 在庫調整             | FR-020                 | SCR-012                            | v0.1.0   |
| API-019 | GET    | `/receipts/{receipt_id}`                        | 入荷実績詳細         | FR-021                 | SCR-013, SCR-015                   | v0.1.0   |
| API-020 | POST   | `/receipts/{receipt_id}/corrections`            | 入荷訂正             | FR-021, FR-038         | SCR-013                            | v0.1.0   |
| API-021 | GET    | `/movements`                                    | 在庫変動一覧         | FR-023, FR-025         | SCR-014                            | v0.1.0   |
| API-022 | GET    | `/movements/{movement_id}`                      | 在庫変動詳細         | FR-024                 | SCR-015, SCR-013                   | v0.1.0   |
| API-023 | GET    | `/sales`                                        | 販売一覧             | FR-026, FR-028         | SCR-016                            | v0.1.0   |
| API-024 | GET    | `/sales/{sale_id}`                              | 販売詳細             | FR-027                 | SCR-017, SCR-018                   | v0.1.0   |
| API-025 | POST   | `/sales/{sale_id}/corrections`                  | 販売訂正・取消・解除 | FR-029                 | SCR-018                            | v0.1.0   |
| API-026 | GET    | `/csv/template`                                 | CSVテンプレート      | FR-030                 | SCR-019                            | v0.1.0   |
| API-027 | POST   | `/csv/previews`                                 | CSV検証              | FR-031                 | SCR-019                            | v0.1.0   |
| API-028 | GET    | `/csv/previews/{preview_id}`                    | CSV確認              | FR-032                 | SCR-020                            | v0.1.0   |
| API-029 | POST   | `/csv/previews/{preview_id}/commit`             | CSV確定              | FR-033, FR-034         | SCR-020                            | v0.1.0   |
| API-030 | GET    | `/csv/imports`                                  | CSV履歴一覧          | FR-035                 | SCR-021                            | v0.1.0   |
| API-031 | GET    | `/csv/imports/{import_id}`                      | CSV履歴詳細          | FR-035                 | SCR-021                            | v0.1.0   |
| API-032 | GET    | `/dashboard`                                    | 基本ダッシュボード   | FR-036                 | SCR-022                            | v0.1.0   |
| API-033 | PUT    | `/products/{product_id}/order-settings`         | 発注条件設定         | FR-037                 | SCR-007                            | v1.0.0   |
| API-034 | GET    | `/analytics/trends`                             | 売上推移             | FR-039                 | SCR-023                            | v1.0.0   |
| API-035 | GET    | `/analytics/products`                           | 商品別売上           | FR-040                 | SCR-023                            | v1.0.0   |
| API-036 | GET    | `/analytics/categories`                         | カテゴリ別売上       | FR-041                 | SCR-023                            | v1.0.0   |
| API-037 | GET    | `/analytics/comparison`                         | 期間比較             | FR-042                 | SCR-023                            | v1.0.0   |
| API-038 | GET    | `/analytics/ranking`                            | 販売ランキング       | FR-043                 | SCR-023                            | v1.0.0   |
| API-039 | POST   | `/forecast-runs`                                | 予測実行             | FR-044                 | SCR-024                            | v1.0.0   |
| API-040 | GET    | `/forecast-runs`                                | 予測実行履歴         | FR-044, FR-046         | SCR-024                            | v1.0.0   |
| API-041 | GET    | `/forecast-runs/{run_id}`                       | 予測実行状態         | FR-044, FR-046         | SCR-024                            | v1.0.0   |
| API-042 | GET    | `/forecast-runs/{run_id}/products`              | 商品別予測一覧       | FR-045, FR-046         | SCR-024                            | v1.0.0   |
| API-043 | GET    | `/forecast-runs/{run_id}/products/{product_id}` | 予測詳細             | FR-045, FR-046, FR-047 | SCR-025                            | v1.0.0   |
| API-044 | GET    | `/risks`                                        | 欠品リスク一覧       | FR-049, FR-050         | SCR-026                            | v1.0.0   |
| API-045 | GET    | `/risks/{product_id}`                           | 欠品リスク詳細       | FR-048, FR-049, FR-051 | SCR-027                            | v1.0.0   |
| API-046 | GET    | `/order-proposals`                              | 発注提案一覧         | FR-052, FR-053, FR-055 | SCR-028                            | v1.0.0   |
| API-047 | GET    | `/order-proposals/{product_id}`                 | 発注提案詳細         | FR-052, FR-054, FR-055 | SCR-029                            | v1.0.0   |
| API-048 | GET    | `/incoming-schedules`                           | 入荷予定一覧         | FR-057, FR-060, FR-038 | SCR-030, SCR-011                   | v1.0.0   |
| API-049 | POST   | `/incoming-schedules`                           | 入荷予定登録         | FR-056                 | SCR-032                            | v1.0.0   |
| API-050 | GET    | `/incoming-schedules/{schedule_id}`             | 入荷予定詳細         | FR-057, FR-060         | SCR-031, SCR-033                   | v1.0.0   |
| API-051 | PATCH  | `/incoming-schedules/{schedule_id}`             | 入荷予定変更         | FR-058                 | SCR-033                            | v1.0.0   |
| API-052 | POST   | `/incoming-schedules/{schedule_id}/cancel`      | 入荷予定取消         | FR-059, FR-060         | SCR-031                            | v1.0.0   |
| API-053 | GET    | `/operations/{request_key}`                     | 操作結果照会         | 共通                   | 共通                               | v0.1.0   |
| API-054 | GET    | `/health/live`                                  | 生存確認             | 共通                   | 共通                               | v0.1.0   |
| API-055 | GET    | `/health/ready`                                 | 準備確認             | 共通                   | 共通                               | v0.1.0   |

## 6. 個別API仕様

全パスは `/api/v1` を先頭に付ける。パス変数はid型（preview_id/request_keyはUUID）。GETはquery、その他はJSON body（multipart例外）。共通エラーは第9章。ログイン・ログアウト・CSV検証以外の更新はIdempotency-Key必須。更新の期待版は第11章。

### API-001：ログイン

- 契約：`POST /api/v1/auth/login` / v0.1.0
- 関連：FR-001 / SCR-001
- 入力：`email:string; password:string`
- 成功：HTTP 200 / `Account`
- 処理・制約：事前作成済み有効アカウントのみ。認証成功時にCookie発行。失敗理由は一般化。

### API-002：ログアウト

- 契約：`POST /api/v1/auth/logout` / v0.1.0
- 関連：FR-002 / SCR-001
- 入力：`なし`
- 成功：HTTP 204 / `なし`
- 処理・制約：サーバー側失効とCookie削除。既失効でも204。

### API-003：認証状態

- 契約：`GET /api/v1/auth/session` / v0.1.0
- 関連：FR-003, FR-004 / SCR-001
- 入力：`なし`
- 成功：HTTP 200 / `Account`
- 処理・制約：未認証401。全業務APIでも独立して認証。ポーリングは無操作期限を延長しない。

### API-004：初期設定状態

- 契約：`GET /api/v1/setup` / v0.1.0
- 関連：FR-006 / SCR-002
- 入力：`なし`
- 成功：HTTP 200 / `Setup`
- 処理・制約：取扱中商品が1件以上かつ全取扱中商品初期化済み、店舗開始日設定済みで完了。

### API-005：店舗開始日設定

- 契約：`PUT /api/v1/setup` / v0.1.0
- 関連：FR-005 / SCR-002
- 入力：`start_date:date; expected_version:version|null`
- 成功：HTTP 200 / `Setup`
- 処理・制約：初回の期待版はnull。初期在庫または販売実績（取消済みを含む）が存在すれば変更不可。数量0の初期在庫も存在とみなす。JST当日以前。未設定時の公開versionはnull（DB内部の初期版は1）。成功時に内部版を加算する。

### API-006：カテゴリ一覧

- 契約：`GET /api/v1/categories` / v0.1.0
- 関連：FR-008 / SCR-003
- 入力：`page; page_size; q?`
- 成功：HTTP 200 / `Page<Category>`
- 処理・制約：名称順、IDで安定化。

### API-007：カテゴリ登録

- 契約：`POST /api/v1/categories` / v0.1.0
- 関連：FR-007 / SCR-003
- 入力：`name:string; description:string|null`
- 成功：HTTP 201 / `Category`
- 処理・制約：trim後1〜50文字、説明200文字以内、完全一致一意。

### API-008：カテゴリ変更

- 契約：`PATCH /api/v1/categories/{category_id}` / v0.1.0
- 関連：FR-009 / SCR-003
- 入力：`name:string; description:string|null; expected_version:version`
- 成功：HTTP 200 / `Category`
- 処理・制約：削除・統合なし。

### API-009：商品一覧・検索

- 契約：`GET /api/v1/products` / v0.1.0
- 関連：FR-011, FR-015 / SCR-004
- 入力：`page; page_size; q?; category_id?; status?; initialized?`
- 成功：HTTP 200 / `Page<Product>`
- 処理・制約：コード・名称の部分一致OR、他条件AND。英字大小無視、検索文字列100文字以内。

### API-010：商品登録

- 契約：`POST /api/v1/products` / v0.1.0
- 関連：FR-010 / SCR-006
- 入力：`product_code:string; name:string; category_id:id; selling_price:int; cost_price:int; description:string|null`
- 成功：HTTP 201 / `Product`
- 処理・制約：コードtrim・ASCII大文字化、[A-Z0-9_-] 1〜50、再利用不可。名称1〜100、説明500、価格0〜999999。

### API-011：商品詳細

- 契約：`GET /api/v1/products/{product_id}` / v0.1.0
- 関連：FR-012 / SCR-005, SCR-007
- 入力：`なし`
- 成功：HTTP 200 / `Product`
- 処理・制約：停止商品も参照可。

### API-012：商品変更

- 契約：`PATCH /api/v1/products/{product_id}` / v0.1.0
- 関連：FR-013 / SCR-007
- 入力：`name:string; category_id:id; selling_price:int; cost_price:int; description:string|null; expected_version:version`
- 成功：HTTP 200 / `Product`
- 処理・制約：コード変更不可。価格変更は過去実績に非遡及。

### API-013：商品取扱停止

- 契約：`POST /api/v1/products/{product_id}/discontinue` / v0.1.0
- 関連：FR-014 / SCR-005
- 入力：`expected_version:version; expected_inventory_version:version|null; expected_schedule_versions?:VersionRef[]`
- 成功：HTTP 200 / `Product`
- 処理・制約：在庫0または未初期化、未入荷なし。再開不可。依存集合も再検証。

### API-014：現在庫一覧

- 契約：`GET /api/v1/inventory` / v0.1.0
- 関連：FR-016, FR-022 / SCR-008
- 入力：`page; page_size; q?; category_id?; status?; stock_state?`
- 成功：HTTP 200 / `Page<Inventory>`
- 処理・制約：未初期化はquantity=null。停止商品参照可。

### API-015：現在庫詳細

- 契約：`GET /api/v1/inventory/{product_id}` / v0.1.0
- 関連：FR-017 / SCR-009, SCR-010, SCR-011, SCR-012
- 入力：`なし`
- 成功：HTTP 200 / `Inventory`
- 処理・制約：商品存在かつ未初期化でも200。

### API-016：初期在庫登録

- 契約：`POST /api/v1/inventory/{product_id}/initialize` / v0.1.0
- 関連：FR-018 / SCR-010
- 入力：`start_date:date; quantity:int; expected_product_version:version; expected_store_version:version`
- 成功：HTTP 201 / `InventoryChange`
- 処理・制約：店舗開始日以上、当日以下。一度のみ。数量0でも履歴作成。

### API-017：入荷実績登録

- 契約：`POST /api/v1/inventory/{product_id}/receipts` / v0.1.0
- 関連：FR-019, FR-038 / SCR-011
- 入力：`receipt_date:date; quantity:int; unit_cost:int; note:string|null; expected_inventory_version:version; incoming_schedule_id?:id|null; expected_schedule_version?:version|null`
- 成功：HTTP 201 / `ReceiptChange`
- 処理・制約：取扱中・初期化済み。数量正、価格範囲内、日付商品開始日以上当日以下。v1のみ予定連携、手動指定、同一商品・未入荷以内。

### API-018：在庫調整

- 契約：`POST /api/v1/inventory/{product_id}/adjustments` / v0.1.0
- 関連：FR-020 / SCR-012
- 入力：`adjustment_date:date; direction:in|out; quantity:int; adjustment_reason:string; reason_detail:string; expected_inventory_version:version`
- 成功：HTTP 201 / `InventoryChange`
- 処理・制約：商品開始日以降かつJST当日以前のadjustment_dateをbusiness_dateに保存、正数量、理由区分と方向はDB設計7.6、詳細1〜500。負在庫不可。

### API-019：入荷実績詳細

- 契約：`GET /api/v1/receipts/{receipt_id}` / v0.1.0
- 関連：FR-021 / SCR-013, SCR-015
- 入力：`なし`
- 成功：HTTP 200 / `Receipt`
- 処理・制約：元値、有効値、訂正履歴、在庫版、関連予定版を取得。

### API-020：入荷訂正

- 契約：`POST /api/v1/receipts/{receipt_id}/corrections` / v0.1.0
- 関連：FR-021, FR-038 / SCR-013
- 入力：`quantity:int; reason:string; expected_version:version; expected_inventory_version:version; expected_schedule_version?:version|null`
- 成功：HTTP 201 / `ReceiptChange`
- 処理・制約：直前有効値との差分、同値拒否、0取消相当。停止商品は結果在庫0のみ。取消予定への訂正不可。

### API-021：在庫変動一覧

- 契約：`GET /api/v1/movements` / v0.1.0
- 関連：FR-023, FR-025 / SCR-014
- 入力：`page; page_size; product_id?; q?; category_id?; movement_type?; date_kind?; date_from?; date_to?`
- 成功：HTTP 200 / `Page<Movement>`
- 処理・制約：業務日または記録日JST、記録日時降順＋ID。

### API-022：在庫変動詳細

- 契約：`GET /api/v1/movements/{movement_id}` / v0.1.0
- 関連：FR-024 / SCR-015, SCR-013
- 入力：`なし`
- 成功：HTTP 200 / `Movement`
- 処理・制約：発生元IDと元値・有効値を区別。

### API-023：販売一覧

- 契約：`GET /api/v1/sales` / v0.1.0
- 関連：FR-026, FR-028 / SCR-016
- 入力：`page; page_size; product_id?; q?; category_id?; mode?; status?; corrected?; date_from?; date_to?`
- 成功：HTTP 200 / `Page<Sale>`
- 処理・制約：既定valid、販売日降順・商品コード昇順・ID。

### API-024：販売詳細

- 契約：`GET /api/v1/sales/{sale_id}` / v0.1.0
- 関連：FR-027 / SCR-017, SCR-018
- 入力：`なし`
- 成功：HTTP 200 / `Sale`
- 処理・制約：元値・有効値・訂正履歴・CSV元・変動参照。

### API-025：販売訂正・取消・解除

- 契約：`POST /api/v1/sales/{sale_id}/corrections` / v0.1.0
- 関連：FR-029 / SCR-018
- 入力：`action:correct|cancel|restore; quantity?:int; sales_amount?:int; reason:string; expected_version:version; expected_inventory_version?:version`
- 成功：HTTP 201 / `SaleChange`
- 処理・制約：cancelは数量金額を送らず0にする。correct/restoreは両値必須。normalはexpected_inventory_version必須（差分0でも照合）、historicalは在庫差分なし。

### API-026：CSVテンプレート

- 契約：`GET /api/v1/csv/template` / v0.1.0
- 関連：FR-030 / SCR-019
- 入力：`なし`
- 成功：HTTP 200 / `CSV`
- 処理・制約：UTF-8、4列、ダウンロード。

### API-027：CSV検証

- 契約：`POST /api/v1/csv/previews` / v0.1.0
- 関連：FR-031 / SCR-019
- 入力：`multipart: file; mode:normal|historical`
- 成功：HTTP 201 / `Preview`
- 処理・制約：設定完了必須、5MiB/5000行、検証エラーは保存可能なら201 invalid。

### API-028：CSV確認

- 契約：`GET /api/v1/csv/previews/{preview_id}` / v0.1.0
- 関連：FR-032 / SCR-020
- 入力：`page; page_size`
- 成功：HTTP 200 / `Preview`
- 処理・制約：作成セッションのみ、期限・消費状態を返す。期限切れ410。

### API-029：CSV確定

- 契約：`POST /api/v1/csv/previews/{preview_id}/commit` / v0.1.0
- 関連：FR-033, FR-034 / SCR-020
- 入力：`なし`
- 成功：HTTP 201 / `Import`
- 処理・制約：保存済みmodeを使用、全件再検証・原子登録。失敗履歴を確定。

### API-030：CSV履歴一覧

- 契約：`GET /api/v1/csv/imports` / v0.1.0
- 関連：FR-035 / SCR-021
- 入力：`page; page_size; mode?; status?; date_from?; date_to?`
- 成功：HTTP 200 / `Page<Import>`
- 処理・制約：成功・失敗を表示、登録時集計は不変。

### API-031：CSV履歴詳細

- 契約：`GET /api/v1/csv/imports/{import_id}` / v0.1.0
- 関連：FR-035 / SCR-021
- 入力：`なし`
- 成功：HTTP 200 / `Import`
- 処理・制約：安全な失敗理由、登録時件数・金額・期間。

### API-032：基本ダッシュボード

- 契約：`GET /api/v1/dashboard` / v0.1.0
- 関連：FR-036 / SCR-022
- 入力：`date_from?; date_to?`
- 成功：HTTP 200 / `Dashboard`
- 処理・制約：設定完了必須。既定直近7日。未登録日と0区別、現行仕入単価による概算。

### API-033：発注条件設定

- 契約：`PUT /api/v1/products/{product_id}/order-settings` / v1.0.0
- 関連：FR-037 / SCR-007
- 入力：`lead_time_days:int; safety_stock:int; expected_version:version|null`
- 成功：HTTP 200 / `OrderSettings`
- 処理・制約：取扱中のみ、1〜7日、見直し1日固定。初回null。

### API-034：売上推移

- 契約：`GET /api/v1/analytics/trends` / v1.0.0
- 関連：FR-039 / SCR-023
- 入力：`date_from?; date_to?; granularity?; product_id?; category_id?`
- 成功：HTTP 200 / `Trend`
- 処理・制約：日・月曜始まり週・暦月。部分区間を明示。

### API-035：商品別売上

- 契約：`GET /api/v1/analytics/products` / v1.0.0
- 関連：FR-040 / SCR-023
- 入力：`date_from?; date_to?; category_id?; product_id?; page; page_size; sort?`
- 成功：HTTP 200 / `Page<Aggregate>`
- 処理・制約：有効値、停止商品含む。現在カテゴリ。

### API-036：カテゴリ別売上

- 契約：`GET /api/v1/analytics/categories` / v1.0.0
- 関連：FR-041 / SCR-023
- 入力：`date_from?; date_to?; category_id?; page; page_size; sort?`
- 成功：HTTP 200 / `Page<Aggregate>`
- 処理・制約：Should。現在カテゴリで集計。

### API-037：期間比較

- 契約：`GET /api/v1/analytics/comparison` / v1.0.0
- 関連：FR-042 / SCR-023
- 入力：`date_from; date_to; compare_from; compare_to; product_id?; category_id?`
- 成功：HTTP 200 / `Comparison`
- 処理・制約：比較元0またはデータなしなら増減率null。期間日数を明示。

### API-038：販売ランキング

- 契約：`GET /api/v1/analytics/ranking` / v1.0.0
- 関連：FR-043 / SCR-023
- 入力：`date_from?; date_to?; category_id?; metric?; limit?`
- 成功：HTTP 200 / `Ranking`
- 処理・制約：金額または数量、同値は商品コードで安定化。

### API-039：予測実行

- 契約：`POST /api/v1/forecast-runs` / v1.0.0
- 関連：FR-044 / SCR-024
- 入力：`scope:all|product; product_id?:id; reference_date?:date`
- 成功：HTTP 202 / `Run`
- 処理・制約：設定完了・採用モデル必須。基準日JST前日、対象固定。202。

### API-040：予測実行履歴

- 契約：`GET /api/v1/forecast-runs` / v1.0.0
- 関連：FR-044, FR-046 / SCR-024
- 入力：`page; page_size; status?`
- 成功：HTTP 200 / `Page<Run>`
- 処理・制約：受理順降順。

### API-041：予測実行状態

- 契約：`GET /api/v1/forecast-runs/{run_id}` / v1.0.0
- 関連：FR-044, FR-046 / SCR-024
- 入力：`なし`
- 成功：HTTP 200 / `Run`
- 処理・制約：実行状態と商品件数、未処理を別計上。

### API-042：商品別予測一覧

- 契約：`GET /api/v1/forecast-runs/{run_id}/products` / v1.0.0
- 関連：FR-045, FR-046 / SCR-024
- 入力：`page; page_size; status?; q?`
- 成功：HTTP 200 / `Page<Forecast>`
- 処理・制約：充足性、結果状態、有効性を別表示。

### API-043：予測詳細

- 契約：`GET /api/v1/forecast-runs/{run_id}/products/{product_id}` / v1.0.0
- 関連：FR-045, FR-046, FR-047 / SCR-025
- 入力：`なし`
- 成功：HTTP 200 / `Forecast`
- 処理・制約：成功時14日値、無効でも履歴閲覧可、判断には利用不可。

### API-044：欠品リスク一覧

- 契約：`GET /api/v1/risks` / v1.0.0
- 関連：FR-049, FR-050 / SCR-026
- 入力：`page; page_size; q?; category_id?; risk_status?`
- 成功：HTTP 200 / `RiskPage`
- 処理・制約：全取扱中集計をフィルタ前に計算。

### API-045：欠品リスク詳細

- 契約：`GET /api/v1/risks/{product_id}` / v1.0.0
- 関連：FR-048, FR-049, FR-051 / SCR-027
- 入力：`なし`
- 成功：HTTP 200 / `Risk`
- 処理・制約：現在庫0は予測なしでも欠品リスク。将来推移は有効予測のみ。

### API-046：発注提案一覧

- 契約：`GET /api/v1/order-proposals` / v1.0.0
- 関連：FR-052, FR-053, FR-055 / SCR-028
- 入力：`page; page_size; q?; category_id?; proposal_status?`
- 成功：HTTP 200 / `ProposalPage`
- 処理・制約：全取扱中集計と絞込件数を分離。判断不能はnull。

### API-047：発注提案詳細

- 契約：`GET /api/v1/order-proposals/{product_id}` / v1.0.0
- 関連：FR-052, FR-054, FR-055 / SCR-029
- 入力：`なし`
- 成功：HTTP 200 / `Proposal`
- 処理・制約：根拠・期間・最短入荷日・日別補正・早期欠品警告。

### API-048：入荷予定一覧

- 契約：`GET /api/v1/incoming-schedules` / v1.0.0
- 関連：FR-057, FR-060, FR-038 / SCR-030, SCR-011
- 入力：`page; page_size; product_id?; status?; overdue?; date_from?; date_to?`
- 成功：HTTP 200 / `Page<Schedule>`
- 処理・制約：手動連携候補は商品一致・未完了・未取消。遅延別フラグ。

### API-049：入荷予定登録

- 契約：`POST /api/v1/incoming-schedules` / v1.0.0
- 関連：FR-056 / SCR-032
- 入力：`product_id:id; order_date:date; scheduled_date:date; scheduled_quantity:int; external_order_reference:string|null; note:string|null`
- 成功：HTTP 201 / `Schedule`
- 処理・制約：取扱中・初期化済み、予定数量正、日付条件FR-056。在庫変更なし。

### API-050：入荷予定詳細

- 契約：`GET /api/v1/incoming-schedules/{schedule_id}` / v1.0.0
- 関連：FR-057, FR-060 / SCR-031, SCR-033
- 入力：`なし`
- 成功：HTTP 200 / `Schedule`
- 処理・制約：有効入荷・未入荷・取消数量、関連実績、変更履歴。

### API-051：入荷予定変更

- 契約：`PATCH /api/v1/incoming-schedules/{schedule_id}` / v1.0.0
- 関連：FR-058 / SCR-033
- 入力：`scheduled_date:date; scheduled_quantity:int; external_order_reference:string|null; note:string|null; reason:string; expected_version:version`
- 成功：HTTP 200 / `Schedule`
- 処理・制約：完了・取消不可、受入済数量未満不可。日付変更時のみ新日付条件。

### API-052：入荷予定取消

- 契約：`POST /api/v1/incoming-schedules/{schedule_id}/cancel` / v1.0.0
- 関連：FR-059, FR-060 / SCR-031
- 入力：`reason:string; expected_version:version`
- 成功：HTTP 200 / `Schedule`
- 処理・制約：残数量のみ取消。在庫変更なし。

### API-053：操作結果照会

- 契約：`GET /api/v1/operations/{request_key}` / v0.1.0
- 関連：共通 / 共通
- 入力：`なし`
- 成功：HTTP 200 / `Operation`
- 処理・制約：作成セッション限定。未確定・不存在は業務操作の成功とみなさない。照会は無操作期限を延長しない。pendingはhttp_status/resultともnull、存在しない操作・他セッションは404。

### API-054：生存確認

- 契約：`GET /api/v1/health/live` / v0.1.0
- 関連：共通 / 共通
- 入力：`なし`
- 成功：HTTP 200 / `Health`
- 処理・制約：公開最小情報、依存詳細なし。

### API-055：準備確認

- 契約：`GET /api/v1/health/ready` / v0.1.0
- 関連：共通 / 共通
- 入力：`なし`
- 成功：HTTP 200 / `Health`
- 処理・制約：DB等必須依存が利用不可なら503。

### 6.1 応答型辞書

以下は公開DTOでありDB行の直接シリアライズではない。秘密・内部指紋・成果物URIは公開しない。履歴は前後値と操作日時・操作者IDを含む。

- **Account**：`id:id, email:string`

- **Setup**：`start_date:date|null, version:version|null, status:unset|in_progress|completed, active_count:int, initialized_count:int, uninitialized_count:int, can_change_start_date:bool`

- **Category**：`id:id, name:string, description:string|null, version:version`

- **Product**：`id:id, product_code:string, name:string, category_id:id, category_name:string, selling_price:int, cost_price:int, description:string|null, status:active|discontinued, initialized:bool, version:version, order_settings?:OrderSettings|null`

- **Inventory**：`product:Product, start_date:date|null, quantity:int|null, version:version|null, last_movement_no:version|null, inventory_value:string|null, as_of:datetime`

- **InventoryChange**：`inventory:Inventory, movement:Movement`

- **Receipt**：`id:id, product_id:id, receipt_date:date, original_quantity:int, effective_quantity:int, unit_cost:int, note:string|null, version:version, inventory_version:version, incoming_schedule_id?:id|null, schedule_version?:version|null, corrections:ReceiptCorrection[]`

- **ReceiptCorrection**：`id:id, correction_no:version, quantity_before:int, quantity_after:int, reason:string, business_date:date, created_at:datetime, created_by:id`

- **ReceiptChange**：`receipt:Receipt, inventory:Inventory, movement:Movement, schedule?:Schedule|null`

- **Movement**：`id:id, product_id:id, movement_no:version, movement_type:string, business_date:date, quantity_delta:int, quantity_before:int|null, quantity_after:int, receipt_id:id|null, receipt_correction_id:id|null, sale_id:id|null, sale_correction_id:id|null, adjustment_reason:string|null, reason_detail:string|null, note:string|null, created_at:datetime, created_by:id`

- **Sale**：`id:id, product_id:id, product_code:string, sales_date:date, mode:normal|historical, status:valid|canceled, original_quantity:int, original_amount:int, effective_quantity:int, effective_amount:int, csv_import_id:id, csv_row_no:int, version:version, inventory_version:version|null, corrections?:SaleCorrection[], movement_ids?:id[]`

- **SaleCorrection**：`id:id, correction_no:version, action:string, status_before:string, status_after:string, quantity_before:int, quantity_after:int, amount_before:int, amount_after:int, reason:string, business_date:date, created_at:datetime, created_by:id`

- **SaleChange**：`sale:Sale, inventory:Inventory|null, movement:Movement|null`

- **Preview**：`preview_id:uuid, filename:string, mode:string, status:valid|invalid, row_count:int, error_count:int, expires_at:datetime, consumed_at:datetime|null, rows:Page<PreviewRow>, errors:FieldError[], errors_truncated:bool, inspection_complete:bool, valid_count:int, invalid_count:int, product_count:int, sales_date_from:date|null, sales_date_to:date|null, created_at:datetime, product_snapshots:Page<PreviewProduct>, quantity_total:string|null, amount_total:string|null`

- **PreviewProduct**：`product_id:id, product_name:string, quantity_before:int|null, quantity_after:int|null, quantity_delta:string|null`

- **PreviewRow**：`row_no:int, source_record_no:int, error_count:int, product_code:string|null, product_id:id|null, sales_date:date|null, quantity:int|null, sales_amount:int|null, errors:FieldError[]`

- **Import**：`id:id, preview_id:uuid, filename:string, mode:string, status:success|failed, planned_count:int, registered_count:int, product_count:int, sales_date_from:date|null, sales_date_to:date|null, quantity_total:string, amount_total:string, movement_count:int, failure_code:string|null, failure_detail:string|null, created_at:datetime, created_by:id`

- **Dashboard**：`date_from:date, date_to:date, amount_total:string, quantity_total:string, registered_days:int, daily:Bucket[], active_count:int, stock_total:string, inventory_value:string, zero_count:int, uninitialized_count:int, as_of:datetime`

- **Bucket**：`date_from:date, date_to:date, amount:string|null, quantity:string|null, registered_days:int, partial:bool`

- **OrderSettings**：`product_id:id, lead_time_days:int, safety_stock:int, review_days:1, version:version`

- **Trend**：`date_from:date, date_to:date, granularity:day|week|month, amount_total:string, quantity_total:string, buckets:Bucket[], registered_days:int`

- **Aggregate**：`id:id, name:string, amount:string|null, quantity:string|null, registered_days:int, share:number|null`

- **Comparison**：`current:Bucket, previous:Bucket, amount_delta:string|null, quantity_delta:string|null, amount_change_rate:number|null, quantity_change_rate:number|null`

- **Ranking**：`metric:amount|quantity, items:Aggregate[], date_from:date, date_to:date`

- **Run**：`id:id, reference_date:date, model_version:string, status:queued|running|completed|partial|unavailable|failed, target_count:int, pending_count:int, success_count:int, unavailable_count:int, failed_count:int, created_at:datetime, started_at:datetime|null, finished_at:datetime|null, error_code:string|null`

- **Forecast**：`run_id:id, product_id:id, result_id:id, status:pending|success|unavailable|failed, validity:valid|superseded|needs_refresh|expired|out_of_scope|null, validity_reasons:string[], reference_date:date, model_version:string, method:string|null, generated_at:datetime|null, quantity_total:number|null, input_summary:InputSummary, reason_code:string|null, daily:ForecastDay[]`

- **InputSummary**：`input_from:date|null, input_to:date|null, zero_days:int|null, positive_days:int|null, missing_rate:number|null, condition_version:string|null, observed_days:int|null, missing_days:int|null, eligible:bool|null, reason_codes:string[]`

- **ForecastDay**：`date:date, quantity:number`

- **Risk**：`product:Product, as_of:datetime, reference_date:date, forecast_result_id:id|null, current_quantity:int|null, safety_stock:int|null, risk_status:stockout|below_safety|none|unknown, reason_codes:string[], first_stockout_date:date|null, min_projected_quantity:number|null, max_shortage:number|null, first_below_safety_date:date|null, early_stockout:bool|null, projection:ProjectionDay[]`

- **ProjectionDay**：`date:date, demand:number, registered_sales:int, residual_demand:number, incoming_quantity:string, projected_quantity:number`

- **RiskPage**：`items:Risk[], page:int, page_size:int, total:int, counts:RiskCounts, as_of:datetime`

- **RiskCounts**：`stockout:int, below_safety:int, none:int, unknown:int`

- **Proposal**：`product:Product, as_of:datetime, reference_date:date, status:available|unavailable, required_quantity:number|null, available_quantity:string|null, recommended_quantity:string|null, reason_codes:string[], forecast_result_id:id|null, current_quantity:int|null, settings:OrderSettings|null, horizon_from:date|null, horizon_to:date|null, earliest_arrival:date|null, demand_total:number|null, incoming_total:string|null, basic_quantity:string|null, supplemental_quantity:string|null, early_stockout:bool|null, projection:ProjectionDay[], included_schedules:Schedule[], excluded_schedules:Schedule[], formula_version:string`

- **ProposalPage**：`items:Proposal[], page:int, page_size:int, total:int, available_count:int, unavailable_count:int, positive_count:int, zero_count:int, as_of:datetime`

- **Schedule**：`id:id, product_id:id, order_date:date, scheduled_date:date, scheduled_quantity:int, received_quantity:int, outstanding_quantity:int, canceled_quantity:int, status:scheduled|partial|completed|canceled, overdue:bool, external_order_reference:string|null, note:string|null, version:version, receipt_ids?:id[], changes?:ScheduleChange[]`

- **ScheduleChange**：`id:id, action:edit|cancel, before_values:ScheduleSnapshot, after_values:ScheduleSnapshot, reason:string, created_at:datetime, created_by:id`

- **ScheduleSnapshot**：`external_order_reference:string|null, scheduled_date:date, scheduled_quantity:int, note:string|null, canceled_quantity:int, canceled_at:datetime|null`

- **Operation**：`request_key:uuid, status:pending|success|failed, http_status:int|null, result:object|null`

- **Health**：`status:ok|unavailable`

- **FieldError**：`field:string|null, row_no:int|null, code:string, message:string`

**Phase 2-Jで確定した設計契約**

FIX-003/004：Scheduleにexternal_order_reference（任意100文字）を返す。変更理由1〜500文字必須。

FIX-026/027：Previewに期間、正常・異常件数、商品別予定在庫、検査完了、診断総数・省略、ページ情報。確定失敗応答にimport_id、販売一覧にimport_idフィルタ。

FIX-028〜030：予測生成日時・充足性・合計、最小推移・最大不足・安全在庫割れ日・早期警告、提案必要量・利用可能量・算出根拠・状態別集計を返す。

## 7. 認証・認可

サーバー側セッション、HttpOnly/Secure/SameSite Cookieを基本案とする。ログイン以外の業務操作は認証必須。ログアウトは失効済みでもCookie削除。無操作30分・絶対12時間、無効化・資格変更で失効。CSRFは状態変更全般（ログイン含む）に適用し方式は2-Eで確定。役割別権限は対象外。プレビュー・操作照会は所有者限定、他者には404。

**Phase 2-Jで確定した設計契約**

FIX-020：CSVプレビュー・操作結果照会は認証済みの作成セッションID一致を必須とし、不一致は404。操作キーの一意性はアカウント単位を維持し、別セッションから同一キーで再実行しない。セッション失効後は参照・再送不可。セッションIDは再利用せず、履歴側はFKなしの不変識別子として保持する。再ログイン後に結果不明なら共有業務履歴を確認し、新キーで盲目的に再実行しない。

FIX-031：状態変更はOrigin完全一致とX-StockPilot-CSRF:1、Cookieは\_\_Host-stockpilot_session。

## 8. 入力検証

数量0〜999999999、入荷・予定・調整は1以上、金額0〜999999999999999、単価0〜999999。数量0なら売上金額0。理由trim後1〜500。日付はJST基準でサーバー検証。通常販売は商品開始日以降、過去販売は開始日前、双方当日以前・初期化済み。停止商品は過去販売と許可された訂正のみ。DB制約とサービス検証を併用。

## 9. エラーレスポンス

RFC 9457に準拠する基本案。application/problem+json。typeはabout:blank、title/status/detail/instanceに加えcode/request_id/errorsを返す。内部例外・SQL・秘密は非公開。

```json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "最新情報を取得してください。",
  "code": "VERSION_CONFLICT",
  "request_id": "example",
  "errors": []
}
```

| HTTP | code例                                                                                                    | 意味                  |
| ---- | --------------------------------------------------------------------------------------------------------- | --------------------- |
| 400  | MALFORMED_REQUEST                                                                                         | 構文不正              |
| 401  | UNAUTHENTICATED                                                                                           | 未認証                |
| 403  | CSRF_REJECTED                                                                                             | CSRF拒否              |
| 404  | NOT_FOUND                                                                                                 | 不存在・所有者不一致  |
| 409  | VERSION_CONFLICT / DUPLICATE / INSUFFICIENT_STOCK / INVALID_STATE / IDEMPOTENCY_MISMATCH / SETUP_REQUIRED | 業務競合              |
| 410  | PREVIEW_EXPIRED                                                                                           | 期限切れ              |
| 413  | FILE_TOO_LARGE                                                                                            | サイズ超過            |
| 415  | UNSUPPORTED_MEDIA_TYPE                                                                                    | 形式不正              |
| 422  | VALIDATION_ERROR                                                                                          | 入力制約違反          |
| 429  | RATE_LIMITED                                                                                              | 制限超過、Retry-After |
| 500  | INTERNAL_ERROR                                                                                            | 予期しない障害        |
| 503  | SERVICE_UNAVAILABLE / RESULT_UNKNOWN                                                                      | 一時障害・結果不明    |

## 10. 検索・ソート・ページネーション

offset方式、page既定1、page_size既定20・最大100。空結果200、total=0。許可リストのソートのみ、IDを末尾に追加。複数フィルタAND、検索文字はSQL LIKEの特殊文字をリテラル扱い。集計期間は両端含む、最大366日暫定。ダッシュボード7日、分析30日を既定とする。片端のみ指定は422。記録日検索はJST半開区間をUTC変換。ランキングlimit既定10・最大100を暫定採用。ページ間の更新による移動は許容、単一応答内は一貫したスナップショット。

## 11. 冪等性・同時実行制御

Idempotency-KeyはUUID。主体・操作種別・対象・正規化入力・期待版を照合。認証と内容照合後、確定済み同一キーは期限・最新版検査より先に保存結果を返す。異内容409。未確定は同一キー再試行または照会、確定失敗後の修正は新キー。業務更新と成功記録は同一トランザクション。DB設計12章のロック順を使用し、依存版も照合。予定連携入荷・訂正時は予定版を更新して競合を検出する。CSV失敗記録は別トランザクション、キー排他を保持。

```mermaid
sequenceDiagram
 participant UI
 participant API
 participant DB
 UI->>API: 更新 + UUID + expected_version
 API->>DB: 認証・操作キー照合
 alt 確定済み同一内容
 DB-->>API: 保存結果
 else 新規
 API->>DB: ロック・再検証・原子更新
 DB-->>API: 確定結果
 end
 API-->>UI: 結果
```

**Phase 2-Jで確定した設計契約**

FIX-005：保存HTTP状態とbodyを再送、新request_id。

FIX-008：商品ロック下で未入荷集合再確認。

## 12. CSVアップロード・インポート

UTF-8、sales_date,product_code,quantity,sales_amount の4列。余分・重複ヘッダー拒否。5MiB=5242880 bytes、解析データ5000行。FR-030・NFR-008に一致。プレビュー30分暫定、原本恒久保存なし。行エラーはページ化し、総数と省略を表示。確定時は保存値・所有者・期限・設定・重複・商品状態・合計在庫を再検証。通常のみ在庫減算、過去はなし。検証・確認取消は登録履歴対象外。登録失敗は業務rollback後に失敗履歴を記録し、記録不能なら結果不明。

```mermaid
sequenceDiagram
 participant UI
 participant API
 participant DB
 UI->>API: multipart CSV
 API->>DB: 検証結果保存
 API-->>UI: preview_id
 UI->>API: 確定 + UUID
 API->>DB: 所有者・期限・業務再検証
 alt 全件成功
 API->>DB: 販売・在庫・履歴をcommit
 else 失敗
 API->>DB: rollback後失敗記録
 end
 API-->>UI: 確定結果
```

## 13. 需要予測の非同期処理

受理202、Locationは実行詳細URL。対象集合・採用版・基準日固定。ポーリング暫定2秒、終端で停止、429/503時バックオフ。120秒以内の結果確定を目標ではなくNFR-009の受入条件として扱う。ジョブ実装は2-H/2-I。成功は14日連続有限非負。入力変更・期限・採用版・停止・旧版を別理由で判定。無効結果を発注に使用しない。FR-046に従い最新の有効な成功結果を使用する。新規実行中・失敗時も有効条件を満たす旧成功を利用し、最新実行状態を別表示する。

```mermaid
stateDiagram-v2
 [*] --> queued
 queued --> running
 queued --> failed
 running --> completed
 running --> partial
 running --> unavailable
 running --> failed
```

将来在庫は当日残需要=max(0,当日予測−当日有効販売)、当日現在庫＋有効未入荷−残需要、翌日以降は前日推移＋入荷−予測。遅延除外、既入荷再加算なし。発注期間はlead+1日、最短入荷日は基準当日+lead。基本=max(0,ceil(期間需要+安全在庫−現在庫−期間内入荷))、補正=max(0,ceil(安全在庫−最短入荷日以降期間内最小推移))、最終は両者のmax。最短入荷前リスクを警告。計算詳細・数値誤差は2-Hで検証。

## 14. セキュリティ・性能・運用

HTTPS TLS1.2以上、CORS許可リスト、CSRF/XSS対策、秘密をログに出さない。ログはrequest_id、操作種別、結果、時間を記録。公開healthは最小情報。NFR-006 API p95一覧・詳細・検索・単一更新1秒、集計3秒、5並行warm各100以上。CSV検証・登録各30秒、予測120秒。実測は後続。OpenAPIは実装から生成し契約との差分をテストする。

**Phase 2-Jで確定した設計契約**

FIX-018：readinessは基本業務と予測を区別、基本必須依存不可503、Workerのみ不可は基本200・予測不可。

## 15. リリースごとの対象範囲

v0.1.0：35 API。v1.0.0追加：20 API。入荷・商品詳細・ダッシュボード等はv1で拡張。v0.1では予定関連入力を拒否し、ML依存なし。

## 16. 関連要件・設計との対応関係

### 16.1 機能要件対応

| FR     | 名称                     | API                                |
| ------ | ------------------------ | ---------------------------------- |
| FR-001 | ログイン                 | API-001                            |
| FR-002 | ログアウト               | API-002                            |
| FR-003 | 認証状態の確認           | API-003                            |
| FR-004 | 未認証アクセスの制限     | API-003                            |
| FR-005 | 在庫管理開始日の設定     | API-005                            |
| FR-006 | 初期設定状況の確認       | API-004                            |
| FR-007 | カテゴリ登録             | API-007                            |
| FR-008 | カテゴリ一覧取得         | API-006                            |
| FR-009 | カテゴリ変更             | API-008                            |
| FR-010 | 商品登録                 | API-010                            |
| FR-011 | 商品一覧取得             | API-009                            |
| FR-012 | 商品詳細取得             | API-011                            |
| FR-013 | 商品情報変更             | API-012                            |
| FR-014 | 商品取扱停止             | API-013                            |
| FR-015 | 商品検索・絞り込み       | API-009                            |
| FR-016 | 現在庫一覧取得           | API-014                            |
| FR-017 | 現在庫詳細取得           | API-015                            |
| FR-018 | 初期在庫登録             | API-016                            |
| FR-019 | 入荷実績登録             | API-017                            |
| FR-020 | 在庫調整                 | API-018                            |
| FR-021 | 入荷実績訂正             | API-019, API-020                   |
| FR-022 | 在庫検索・絞り込み       | API-014                            |
| FR-023 | 入出庫履歴一覧取得       | API-021                            |
| FR-024 | 入出庫履歴詳細取得       | API-022                            |
| FR-025 | 入出庫履歴検索・絞り込み | API-021                            |
| FR-026 | 販売実績一覧取得         | API-023                            |
| FR-027 | 販売実績詳細取得         | API-024                            |
| FR-028 | 販売実績検索・絞り込み   | API-023                            |
| FR-029 | 販売実績訂正             | API-025                            |
| FR-030 | CSVテンプレート取得      | API-026                            |
| FR-031 | CSVアップロード・検証    | API-027                            |
| FR-032 | CSVインポート確認        | API-028                            |
| FR-033 | 通常販売実績インポート   | API-029                            |
| FR-034 | 過去販売実績インポート   | API-029                            |
| FR-035 | CSVインポート履歴取得    | API-030, API-031                   |
| FR-036 | 基本ダッシュボード表示   | API-032                            |
| FR-037 | 商品発注条件管理         | API-033                            |
| FR-038 | 入荷予定連携             | API-017, API-020, API-048          |
| FR-039 | 売上推移分析             | API-034                            |
| FR-040 | 商品別売上分析           | API-035                            |
| FR-041 | カテゴリ別売上分析       | API-036                            |
| FR-042 | 売上期間比較             | API-037                            |
| FR-043 | 販売ランキング表示       | API-038                            |
| FR-044 | 需要予測実行             | API-039, API-040, API-041          |
| FR-045 | 予測データ充足性判定     | API-042, API-043                   |
| FR-046 | 需要予測結果取得         | API-040, API-041, API-042, API-043 |
| FR-047 | 需要予測結果可視化       | API-043                            |
| FR-048 | 将来在庫推移推定         | API-045                            |
| FR-049 | 欠品リスク判定           | API-044, API-045                   |
| FR-050 | 欠品リスク一覧表示       | API-044                            |
| FR-051 | 欠品リスク詳細表示       | API-045                            |
| FR-052 | 推奨発注数量算出         | API-046, API-047                   |
| FR-053 | 発注提案一覧表示         | API-046                            |
| FR-054 | 発注提案根拠表示         | API-047                            |
| FR-055 | 発注判断不能時の案内     | API-046, API-047                   |
| FR-056 | 入荷予定登録             | API-049                            |
| FR-057 | 入荷予定一覧・詳細取得   | API-048, API-050                   |
| FR-058 | 入荷予定変更             | API-051                            |
| FR-059 | 入荷予定取消             | API-052                            |
| FR-060 | 入荷予定状態管理         | API-048, API-050, API-052          |

### 16.2 画面対応

| SCR     | API                                         |
| ------- | ------------------------------------------- |
| SCR-001 | API-001, API-002, API-003                   |
| SCR-002 | API-004, API-005                            |
| SCR-003 | API-006, API-007, API-008                   |
| SCR-004 | API-009                                     |
| SCR-005 | API-011, API-013                            |
| SCR-006 | API-010                                     |
| SCR-007 | API-011, API-012, API-033                   |
| SCR-008 | API-014                                     |
| SCR-009 | API-015                                     |
| SCR-010 | API-015, API-016                            |
| SCR-011 | API-015, API-017, API-048                   |
| SCR-012 | API-015, API-018                            |
| SCR-013 | API-019, API-020, API-022                   |
| SCR-014 | API-021                                     |
| SCR-015 | API-019, API-022                            |
| SCR-016 | API-023                                     |
| SCR-017 | API-024                                     |
| SCR-018 | API-024, API-025                            |
| SCR-019 | API-026, API-027                            |
| SCR-020 | API-028, API-029                            |
| SCR-021 | API-030, API-031                            |
| SCR-022 | API-032                                     |
| SCR-023 | API-034, API-035, API-036, API-037, API-038 |
| SCR-024 | API-039, API-040, API-041, API-042          |
| SCR-025 | API-043                                     |
| SCR-026 | API-044                                     |
| SCR-027 | API-045                                     |
| SCR-028 | API-046                                     |
| SCR-029 | API-047                                     |
| SCR-030 | API-048                                     |
| SCR-031 | API-050, API-052                            |
| SCR-032 | API-049                                     |
| SCR-033 | API-050, API-051                            |

### 16.3 共通・非機能・業務対応

| 要件                        | 設計箇所                       |
| --------------------------- | ------------------------------ |
| CFR-001 / CFR-006           | 4,8章                          |
| CFR-002 / CFR-003 / CFR-004 | 11,12章                        |
| CFR-005 / CFR-007 / CFR-008 | 9,10章                         |
| NFR-019〜028                | 7,14章                         |
| NFR-005〜010                | 10,12〜14章                    |
| NFR-045〜051                | 13章、オフラインは2-H          |
| BR-001〜011 / BF-001〜015   | 5,6,11〜13章（As-IsはAPIなし） |
| AR-001〜007                 | オフライン成果物、公開APIなし  |

### 16.4 DB・コンポーネント対応

| 領域               | テーブル                    | CMP               |
| ------------------ | --------------------------- | ----------------- |
| 認証・設定         | TBL-001〜003                | CMP-003〜004      |
| 商品               | TBL-004〜005、016           | CMP-005           |
| 在庫・履歴         | TBL-006〜009                | CMP-006〜007      |
| 販売・CSV          | TBL-010〜014                | CMP-008〜009      |
| 集計               | TBL-005〜006、010           | CMP-010           |
| 予測               | TBL-019〜023                | CMP-011、016      |
| リスク・提案・予定 | TBL-016〜018、006、010、023 | CMP-012〜014      |
| 共通               | TBL-015                     | CMP-002、015、018 |

## 17. 未決事項・後続工程への引き継ぎ

| ID          | 内容                                                       | 決定工程   |
| ----------- | ---------------------------------------------------------- | ---------- |
| API-TBD-001 | Cookie名・CSRF・CORS・ブラウザ経路・レート上限             | 2-E/2-I    |
| API-TBD-002 | 操作結果のHTTP状態保存方法、失敗・再送契約                 | 2-F/2-G    |
| API-TBD-003 | 依存版・ロック・予定変更時の競合テスト                     | 2-F        |
| API-TBD-004 | CSV期限・エラー上限・BOM等の解析仕様                       | 2-G        |
| API-TBD-005 | 予測充足性・方式・有効性優先順位・入力概要                 | 2-H        |
| API-TBD-006 | 発注根拠の保存要否・数値精度・計算上限                     | 2-H        |
| API-TBD-007 | ページ上限・集計期間・性能検証                             | 2-I/テスト |
| API-TBD-008 | FR-030暫定行数とNFR-008の整合修正                          | 2-J        |
| API-TBD-009 | DTO詳細と画面項目の逐条照合、OpenAPIスキーマ・履歴ページ化 | 2-J/実装   |
| API-TBD-010 | 取消予定の例外訂正運用                                     | 2-F/2-J    |

DB operations.result_dataにHTTP状態を含める案は既存DB設計への追加契約であり2-Fで確認する。予定の依存版更新も同工程で整合確認。既存資料は本PRで変更しない。

## 18. 完了条件

- [x] API一覧・個別契約案・共通型・FR/SCR対応を記載
- [x] 構造チェック用スクリプトを作成
- [ ] レビューで画面項目・要件の意味的整合性を確認
- [ ] Mermaidレンダリング確認
- [ ] ローカルチェック・PRマージ

実装・OpenAPI検証・性能・セキュリティ試験は後続工程。

## 19. 改訂履歴

| 版  | 日付       | 内容                                   |
| --- | ---------- | -------------------------------------- |
| 1.0 | 2026-11-30 | 基本設計レビュー候補作成               |
| 1.1 | 2026-12-01 | Phase 2-J 整合化・本文統合（検証待ち） |
| 1.2 | 2026-12-25 | Phase 4-D：API-004/005/053の詳細契約補完 |
