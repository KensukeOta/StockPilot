# StockPilot データベース設計書

## 1. ドキュメント情報

### 1.1 基本情報

| 項目           | 内容                          |
| -------------- | ----------------------------- |
| ドキュメント名 | StockPilot データベース設計書 |
| プロジェクト名 | StockPilot                    |
| バージョン     | 1.1                           |
| 作成日         | 2026-11-30                    |
| 最終更新日     | 2026-12-01                    |
| 対象工程       | Phase 2-C：データベース設計   |
| 対象リリース   | v0.1.0、v1.0.0                |

### 1.2 関連ドキュメント

| ドキュメント                   | バージョン | 参照先                                                                           |
| ------------------------------ | ---------- | -------------------------------------------------------------------------------- |
| プロジェクト企画書             | 1.2        | [project-proposal.md](../planning/project-proposal.md)                           |
| 業務要件定義書                 | 1.2        | [business-requirements.md](../requirements/business-requirements.md)             |
| 業務フロー定義書               | 1.2        | [business-flow.md](../requirements/business-flow.md)                             |
| 機能要件定義書                 | 1.0        | [functional-requirements.md](../requirements/functional-requirements.md)         |
| 非機能要件定義書               | 1.0        | [non-functional-requirements.md](../requirements/non-functional-requirements.md) |
| 要件トレーサビリティマトリクス | 1.0        | [traceability-matrix.md](../requirements/traceability-matrix.md)                 |
| システム基本設計書             | 1.0        | [system-design.md](./system-design.md)                                           |
| 画面設計書                     | 1.0        | [screen-design.md](./screen-design.md)                                           |

## 2. 本書の目的

### 2.1 目的

本書は、StockPilotにおけるデータベースの基本設計を定義することを目的とする。

要件定義書、システム基本設計書および画面設計書に基づき、業務データの構造、データ間の関連、テーブル、カラム、制約、インデックス、履歴管理、トランザクションおよび同時実行制御の方針を明確にする。

本書を後続のAPI設計、認証・セキュリティ設計、業務処理設計、CSVインポート設計、需要予測・発注提案設計および実装工程の基準として使用する。

### 2.2 本書の対象範囲

本書では、以下を対象とする。

- データベース設計方針
- 共通設計規約
- 論理データモデル
- ER図
- テーブル一覧
- 個別テーブル定義
- データ整合性および制約設計
- インデックス設計
- 履歴管理設計
- トランザクション設計
- 同時実行制御および冪等性設計
- データライフサイクル管理
- マイグレーションおよび初期データ管理方針
- リリースごとの対象範囲
- 関連要件および設計との対応関係
- 未決事項および後続工程への引き継ぎ

### 2.3 本書の対象外

以下は、本書における実装対象外とする。

- PostgreSQL環境の構築
- SQLModelによるモデルの実装
- Alembicマイグレーションの実装
- APIエンドポイントの実装
- 業務処理の実装
- フロントエンドの実装
- 機械学習モデルの学習および評価
- 本番データベースの構築
- 実データを使用した性能試験

設計上の実現可能性を確認するための小規模な技術検証は、必要に応じて実施する。

### 2.4 関連ドキュメントとの関係

本書は、既存の要件定義書およびシステム基本設計書で定義された業務ルール、機能要件、非機能要件および責務分担に従う。

画面設計書で定義された入出力項目、状態、操作およびエラー表示に必要なデータを考慮する。

画面上の表示項目とデータベースのカラムは、必ずしも一対一で対応するものではない。

既存の要件と矛盾する設計上の判断が必要になった場合は、変更理由および影響範囲を明確にし、必要な関連ドキュメントを更新する。

## 3. データベース設計方針

### 3.1 基本方針

単一店舗の業務データを一元管理し、正確性・追跡可能性・保守性を優先する。NFR-005の規模は性能検証の基準であり、登録件数の固定上限ではない。画面単位ではなく業務上の実体と責務を基準にテーブルを分割する。

### 3.2 採用データベース

PostgreSQLを採用する（ADR-003、CMP-015）。トランザクション、参照整合性、整数・日付型、複合一意制約を利用できるためである。SQLModelを永続化モデルの実装に、Alembicをスキーマ変更管理に使用する。具体的なバージョンはPhase 3で決定する。分散DBや分析専用DBは初期リリースでは導入しない。

### 3.3 データベースの責務

業務データの正本として、永続化、参照整合性、一意性、行内制約、原子的な更新を担う。予測モデルの学習や発注計算そのものはDBの責務としない。モデル成果物の実体は別途管理可能とし、版・所在・整合性確認情報を関連付ける。

### 3.4 アプリケーションとの責務分担

| 項目                 | DB                       | バックエンド               |
| -------------------- | ------------------------ | -------------------------- |
| 型・必須・一意・参照 | 型、NOT NULL、UNIQUE、FK | 入力検証、エラー変換       |
| 数量・金額           | 行内CHECK                | 差分計算、範囲検証         |
| 業務状態             | 許容値の制約             | 遷移条件、操作可否         |
| 複数行・表の整合性   | トランザクション、ロック | 最新状態の検証、更新順序   |
| 認証・認可           | 保存データの保護         | 操作者の認証、アクセス制御 |
| 分析・予測           | 必要データの保存・取得   | 集計、推論、有効性判定     |

アプリケーションサービスがトランザクション境界を所有し、リポジトリは独立コミットしない。フロントエンドの検証のみを信用しない。

### 3.5 正規化方針

第3正規形を基本とする。カテゴリ名などのマスタ属性は参照で取得する。一方、実績時点の金額・仕入単価は独立した業務事実として保持し、現在のマスタ価格から再計算しない（BRL-048、BRL-060）。現在庫や有効値の保持は、履歴との整合性を同一トランザクションで保証する場合に限り認める。集計キャッシュ等の追加は性能測定後に判断する。

### 3.6 データ整合性の確保方針

- 商品コードは変更・再利用不可とし、取扱停止後も一意性を維持する。
- 販売実績は商品・販売日の組で一意とし、登録区分や取消状態で一意制約を分割しない。
- 現在庫は非負整数とし、未初期化と初期化済みの0を区別する。
- 現在庫、実績、訂正、変動履歴、関連する入荷予定の更新を一体化する。CSV登録は全件成功または全件失敗とする。
- 更新対象の最新状態をトランザクション内で検証する。操作IDの再利用による二重更新を防ぐ。

複数行にまたがる制約を単純なCHECK制約で保証できるとはみなさない。具体的な制約・排他方式は第8章、第11章、第12章で定義する（CFR-001〜CFR-004）。

### 3.7 履歴保持方針

初期在庫登録は数量0でも履歴を記録する。それ以外の在庫差分0の操作では変動履歴を追加しない。元の販売・入荷実績と訂正履歴を保持し、訂正による差分を反映する。通常販売と過去販売を区別し、過去販売は現在庫を変更しない。取消と有効な数量0を区別する。業務日が過去でも在庫変動前後の数量は処理確定順で記録する。履歴を直接更新・削除する通常業務操作は設けない（BRL-004、BRL-014、BRL-018、BRL-025、BRL-055、BRL-058、BRL-061、BRL-065）。

### 3.8 データ永続化および動的算出の方針

| データ                                     | 基本方針                                                 |
| ------------------------------------------ | -------------------------------------------------------- |
| マスタ・設定・現在庫・実績・履歴           | 永続化                                                   |
| CSV検証結果・操作結果                      | 必要な期間保持。期限と保存範囲は後続設計                 |
| モデル版・予測実行・商品別結果・日別予測値 | 永続化                                                   |
| 初期設定状態・入荷予定状態                 | 業務事実から導出。保持する場合は整合性を保証             |
| 売上集計・概算在庫金額                     | 原則動的算出                                             |
| 将来在庫・欠品リスク・発注提案             | 最新の有効な入力から動的算出を基本案とし、第7.13節で確定 |

推定値は実在庫を変更しない。予測の実行状態と有効性は別概念とする。予測不可・算出不可・未登録を0に置き換えない。発注根拠の保存要否はFR-TBD-036とともに検討する。

### 3.9 リリース段階に応じた設計方針

v0.1.0では認証、初期設定、商品、在庫、販売、CSV、基本ダッシュボードに必要な構造を実装する。v1.0.0で発注条件、入荷予定、モデル・需要予測関連を追加する。初期段階で不要なML依存や多店舗・RBAC用テーブルを導入しない。既存データを維持した移行を第14章で設計する。

## 4. 共通設計規約

### 4.1 命名規則

英小文字のsnake_caseを使用し、予約語・引用符必須の名称を避ける。テーブルは複数形、カラムは意味を表す単数形を基本とする。

| 対象         | 規則・例                             |
| ------------ | ------------------------------------ |
| テーブル     | products                             |
| 主キー       | id（共有主キーの場合はproduct_id等） |
| 外部キー     | product_id                           |
| 業務日       | sales_date                           |
| 時点         | created_at                           |
| 真偽値       | is_active等、肯定形                  |
| 主キー制約   | pk_products                          |
| 外部キー制約 | fk_sales_product_id                  |
| 一意制約     | uq_sales_product_id_sales_date       |
| CHECK制約    | ck_products_unit_price_range         |
| インデックス | ix_sales_sales_date                  |

制約名はPostgreSQLの識別子長制限（通常63バイト）内で一意になるよう調整する。例示名は正式なテーブル定義ではない。

### 4.2 テーブル識別子の管理

設計上のテーブルIDはTBL-001から3桁の連番で採番する。変更・廃止時も再利用しない。DB上の主キーとは別の識別子であり、全テーブルに設計IDを格納する必要はない。第6章を採番の正本とする。

### 4.3 主キー設計方針

| 方式            | 特徴                                               |
| --------------- | -------------------------------------------------- |
| BIGINT IDENTITY | 8バイト、比較・索引が簡潔。単一DBでの採番に適する  |
| UUID            | 16バイト、分散生成が容易。索引・転送サイズが増える |
| 業務キー        | 業務上の意味を持つが、参照先への変更影響が大きい   |

通常の業務テーブルはBIGINT GENERATED ALWAYS AS IDENTITYの代理主キーを基本とする。1対1の従属表は共有主キー、関連表は必要に応じ複合主キーを許容する。商品コード等の業務キーは別途UNIQUE制約で保証する。操作IDはクライアントで生成可能なUUIDを基本案とし、詳細は第12章で定義する。主キーの連番は業務上の処理確定順や件数を保証しない。IDの推測困難性を認可の代替にしない。

### 4.4 外部キー設計方針

参照元・参照先の型を一致させ、必須関連はNOT NULLとする。業務履歴の参照先は原則ON DELETE RESTRICT、ON UPDATE RESTRICTとし、主キーを変更しない。一時データ等に限り削除連鎖を個別に検討する。任意関連のNULLは関連が存在しないことを表す。複合FKやアプリケーション検証により、入荷実績と入荷予定の商品一致等も保証する。

### 4.5 データ型の選定方針

| 用途                   | PostgreSQL型                |
| ---------------------- | --------------------------- |
| 通常の代理主キー・参照 | BIGINT                      |
| 操作識別子             | UUID                        |
| 数量・登録金額         | BIGINT                      |
| 単価・日数             | INTEGER                     |
| 業務日                 | DATE                        |
| 記録日時               | TIMESTAMPTZ                 |
| 真偽                   | BOOLEAN                     |
| 長さ制限付き文字列     | VARCHAR(n)                  |
| 長文                   | TEXT                        |
| 状態コード             | VARCHAR(n) + CHECK          |
| 日別予測値             | DOUBLE PRECISION（第4.8節） |
| 可変構造の補助情報     | JSONB（限定利用）           |

JSONBを商品、販売、在庫などの主要な関係データの代替にしない。文字列長・NULL・デフォルト・制約は個別テーブル定義に明記する。

### 4.6 日付および日時の管理

業務日はAsia/Tokyoの暦日としてDATEで保存する。記録日時はTIMESTAMPTZで時点を保存し、DB接続のタイムゾーンはUTCを基本とする。TIMESTAMPTZは元のタイムゾーン名を保持する型ではない。画面表示と業務日判定はJSTで行う。当日・前日の判定はサーバー側の共通時計を使用する。日付範囲の日時検索はJSTの開始日0時以上、終了翌日0時未満をUTCの時点に変換する。記録日時のみで同時更新の順序を保証せず、商品単位の履歴順序を別途設計する（BRL-012、BRL-057、BRL-058、FR-TBD-014）。

### 4.7 数量および金額の管理

実在庫、実績数量、登録金額は整数で保存し、浮動小数点型を使用しない。BIGINTの物理範囲は-9,223,372,036,854,775,808〜9,223,372,036,854,775,807である。業務上の非負値はCHECKで制約し、変動差分は符号付きとする。

| 項目                           | 設計上の範囲                      |
| ------------------------------ | --------------------------------- |
| 販売・仕入単価、入荷時仕入単価 | 0〜999,999円（既存要件）          |
| 実在庫・販売数量・売上金額     | 0以上の整数                       |
| 入荷登録数量・入荷予定数量     | 1以上の整数                       |
| 訂正後の有効入荷数量           | 0以上の整数                       |
| 販売数量0の実績                | 売上金額も0                       |
| 在庫変動数量                   | 符号付き整数、初期登録以外は0不可 |

個別数量・金額の業務上限は、APIの数値表現と集計・乗算時の安全性を考慮して第7章・第8章で確定する（FR-TBD-008）。BIGINTの物理上限をそのまま入力許容上限としない。JavaScriptの安全整数範囲を超える値は数値のまま無条件に転送しない。集計や在庫金額の乗算は必要に応じNUMERICへ拡張してから演算し、丸め・桁あふれによる暗黙の値変更を禁止する。

### 4.8 予測値および計算値の管理

| 型               | 特徴                                           |
| ---------------- | ---------------------------------------------- |
| NUMERIC          | 十進精度を管理可能。厳密な金額計算に適する     |
| DOUBLE PRECISION | MLの浮動小数点出力と親和性が高い。近似値である |

日別予測需要はDOUBLE PRECISIONを基本とし、0以上かつ正のInfinity未満のCHECKとNOT NULLにより負数・NaN・無限大を拒否する。推論結果も保存前に有限性を検証する。成功結果は14日分が揃うことをトランザクション内で保証する。予測値を表示用に丸めた値で再計算しない。将来在庫の推定は負数・小数を許容し、発注数量は要件に従い切り上げ等を行った非負整数とする。計算途中の非有限値や範囲超過を検出し、算出不可とする。数値誤差の扱い・表示桁・モデル固有の上限はPhase 2-HおよびPhase 6で検証する。

### 4.9 NULLおよびデフォルト値の管理

必須項目はNOT NULLとする。NULLは未設定・該当なし等、個別に定義した意味でのみ使用する。未初期化在庫、未登録販売、取消済み販売、有効な数量0、予測不可を区別する。業務上の入力不足をDEFAULT 0で隠さない。作成日時など機械的に決定できる値はデフォルトを許容する。CHECK単独ではNULLを拒否できないため必要なNOT NULLを併用する。

### 4.10 状態値の管理

固定的な状態コードはVARCHAR(n)とCHECKを基本とする。PostgreSQL ENUMは型として強制できるが、値の廃止・変更時の移行が複雑になり得るため初期採用しない。状態コードは安定した英語識別子、表示名は日本語とし、表示名をキーにしない。状態遷移はバックエンドで検証する。予測実行状態と予測有効性、販売登録区分と取消状態を混同しない。導出可能な状態の永続化要否は個別設計で判断する。

### 4.11 共通カラム

| カラム     | 型          | 適用方針                                    |
| ---------- | ----------- | ------------------------------------------- |
| id         | BIGINT      | 通常の代理主キー                            |
| created_at | TIMESTAMPTZ | 作成時点が必要な表                          |
| updated_at | TIMESTAMPTZ | 更新可能な表                                |
| created_by | BIGINT      | 操作者の追跡が必要な表                      |
| updated_by | BIGINT      | 更新者の追跡が必要な表                      |
| version    | BIGINT      | 楽観的競合検出が必要な表。初期1、更新時加算 |

全表への一律追加は行わない。追記専用履歴に不要な更新日時は設けない。updated_atは更新処理で明示的に設定し、作成日時のデフォルトだけで自動更新されるとはみなさない。システム処理の操作者表現と認証関連データの詳細はPhase 2-Eと整合させる。

### 4.12 削除および無効化方針

商品は物理削除せず取扱停止とする。カテゴリの削除・統合は対象外とする。販売の取消は履歴を残す業務状態の変更であり、削除ではない。入荷予定の取消は未入荷分を対象とし、現在庫を変更しない。履歴の直接削除を通常操作として提供しない。一時CSVデータ、期限切れセッション等は保持方針に従って削除可能とする。公開デモのリセットは業務上の削除操作と区別する。保持期限は第13章で検討する。

### 4.13 テーブル定義の共通記述形式

第7章では、テーブルID、物理名、論理名、目的、対象リリース、関連要件・画面・コンポーネント、関連テーブルを記載する。カラム定義は以下の形式を使用する。

| カラム名 | 論理名 | データ型 | NULL許容 | デフォルト | 制約・説明   |
| -------- | ------ | -------- | -------- | ---------- | ------------ |
| id       | 識別子 | BIGINT   | No       | IDENTITY   | PK（記述例） |

PK、FK、UNIQUE、CHECK、インデックス、更新・削除方針、複数表の整合性条件を別途記載する。未決事項は確定事項と区別し、第17章へ引き継ぐ。

## 5. 論理データモデル

### 5.1 論理設計方針

業務上の実体と責務を単位として論理モデルを定義する。第3章・第4章の規約に従い、元の業務事実、現在の有効値、追記専用履歴を区別する。第6章のテーブルIDを論理実体と物理設計の対応に使用する。本工程では候補構成を定め、第7章でカラム・制約を確定する。ER図の属性は識別子の例示に限定し、完全な物理ER図ではない。単一店舗を前提とし、店舗別の在庫・権限・移動は対象外とする。

### 5.2 データ領域一覧

| データ領域         | 主な責務                       | 関連機能・コンポーネント                                     |
| ------------------ | ------------------------------ | ------------------------------------------------------------ |
| 認証               | アカウント・失効可能な認証状態 | FR-001〜FR-004 / CMP-003                                     |
| 初期設定           | 店舗開始日                     | FR-005〜FR-006 / CMP-004                                     |
| 商品               | カテゴリ・商品                 | FR-007〜FR-015 / CMP-005                                     |
| 在庫               | 現在庫・変動・入荷・訂正       | FR-016〜FR-025 / CMP-006、CMP-007                            |
| 販売               | 実績・訂正                     | FR-026〜FR-029 / CMP-008                                     |
| CSV                | 検証・確定履歴                 | FR-030〜FR-035 / CMP-009                                     |
| 共通               | 操作結果・重複防止             | CFR-003、CFR-004 / CMP-015                                   |
| 発注支援・入荷予定 | 発注条件・予定・変更           | FR-037、FR-038、FR-048〜FR-060 / CMP-005、CMP-012〜CMP-014   |
| 需要予測・モデル   | 実行・結果・版・採用履歴       | FR-044〜FR-047、NFR-048〜NFR-051 / CMP-011、CMP-016、CMP-017 |

売上分析・ダッシュボード（FR-036、FR-039〜FR-043、CMP-010）は既存の業務データを参照し、専用集計表を初期導入しない。

### 5.3 エンティティ一覧

第6章の各テーブル候補を永続化する論理エンティティとする。店舗設定は単一行とし、設定完了状態は商品と初期在庫から導出する。発注提案・将来在庫・欠品リスクは非永続の計算結果を基本案とし、第7.13節で保存要否を確定する。モデル成果物の実体、オフライン評価データはDB格納を必須としない。

### 5.4 エンティティ間の関連

| 親      | 子      | 関連        | 備考         |
| ------- | ------- | ----------- | ------------ |
| TBL-001 | TBL-002 | 1 : 0..N    | 認証         |
| TBL-004 | TBL-005 | 1 : 0..N    | 分類         |
| TBL-005 | TBL-006 | 1 : 0..1    | 現在庫       |
| TBL-005 | TBL-007 | 1 : 0..N    | 変動         |
| TBL-005 | TBL-008 | 1 : 0..N    | 入荷         |
| TBL-008 | TBL-009 | 1 : 0..N    | 訂正         |
| TBL-005 | TBL-010 | 1 : 0..N    | 販売         |
| TBL-010 | TBL-011 | 1 : 0..N    | 訂正         |
| TBL-001 | TBL-012 | 1 : 0..N    | 所有         |
| TBL-012 | TBL-013 | 1 : 0..N    | 検証行       |
| TBL-001 | TBL-014 | 1 : 0..N    | 確定         |
| TBL-014 | TBL-010 | 1 : 0..N    | 登録元       |
| TBL-001 | TBL-015 | 1 : 0..N    | 操作主体     |
| TBL-005 | TBL-016 | 1 : 0..1    | 発注条件     |
| TBL-005 | TBL-017 | 1 : 0..N    | 入荷予定     |
| TBL-017 | TBL-018 | 1 : 0..N    | 変更         |
| TBL-017 | TBL-008 | 0..1 : 0..N | 任意連携     |
| TBL-019 | TBL-020 | 1 : 0..N    | 採用         |
| TBL-019 | TBL-021 | 1 : 0..N    | 実行時採用版 |
| TBL-001 | TBL-021 | 1 : 0..N    | 実行者       |
| TBL-021 | TBL-022 | 1 : 1..N    | 対象         |
| TBL-005 | TBL-022 | 1 : 0..N    | 商品         |
| TBL-022 | TBL-023 | 1 : 0..N    | 日別値       |

上記は主要な業務関連であり、作成者・更新者・操作結果・履歴発生元などの補助参照は個別定義で追加する。履歴の発生元は型別のFKと排他的な組合せ制約を基本案とし、参照整合性のない汎用IDだけに依存しない。初期登録・調整は変動履歴自体に業務事実を保持する。通常販売・入荷・訂正の非ゼロ差分は対応する変動履歴1件と関連付け、初期登録は0でも1件、過去販売やその他の差分0は0件とする。入荷実績と予定は同一商品であることを保証する。CSVプレビューは期限切れで削除でき、確定履歴はプレビューの存在に依存しない。確定済み操作の結果も一時データに依存させない。

### 5.5 全体ER図

```mermaid
erDiagram
    ACCOUNTS {
        bigint id PK
    }
    SESSIONS {
        bigint id PK
    }
    STORE_SETTINGS {
        bigint id PK
    }
    CATEGORIES {
        bigint id PK
    }
    PRODUCTS {
        bigint id PK
    }
    INVENTORIES {
        bigint product_id PK,FK
    }
    INVENTORY_MOVEMENTS {
        bigint id PK
    }
    RECEIPTS {
        bigint id PK
    }
    RECEIPT_CORRECTIONS {
        bigint id PK
    }
    SALES {
        bigint id PK
    }
    SALE_CORRECTIONS {
        bigint id PK
    }
    CSV_PREVIEWS {
        bigint id PK
    }
    CSV_PREVIEW_ROWS {
        bigint id PK
    }
    CSV_IMPORTS {
        bigint id PK
    }
    OPERATIONS {
        bigint id PK
    }
    PRODUCT_ORDER_SETTINGS {
        bigint product_id PK,FK
    }
    INCOMING_SCHEDULES {
        bigint id PK
    }
    INCOMING_SCHEDULE_CHANGES {
        bigint id PK
    }
    MODEL_VERSIONS {
        bigint id PK
    }
    MODEL_ACTIVATIONS {
        bigint id PK
    }
    FORECAST_RUNS {
        bigint id PK
    }
    FORECAST_PRODUCT_RESULTS {
        bigint id PK
    }
    FORECAST_DAILY_VALUES {
        bigint id PK
    }
    ACCOUNTS ||--o{ SESSIONS : "認証"
    CATEGORIES ||--o{ PRODUCTS : "分類"
    PRODUCTS ||--o| INVENTORIES : "現在庫"
    PRODUCTS ||--o{ INVENTORY_MOVEMENTS : "変動"
    PRODUCTS ||--o{ RECEIPTS : "入荷"
    RECEIPTS ||--o{ RECEIPT_CORRECTIONS : "訂正"
    PRODUCTS ||--o{ SALES : "販売"
    SALES ||--o{ SALE_CORRECTIONS : "訂正"
    ACCOUNTS ||--o{ CSV_PREVIEWS : "所有"
    CSV_PREVIEWS ||--o{ CSV_PREVIEW_ROWS : "検証行"
    ACCOUNTS ||--o{ CSV_IMPORTS : "確定"
    CSV_IMPORTS ||--o{ SALES : "登録元"
    ACCOUNTS ||--o{ OPERATIONS : "操作主体"
    PRODUCTS ||--o| PRODUCT_ORDER_SETTINGS : "発注条件"
    PRODUCTS ||--o{ INCOMING_SCHEDULES : "入荷予定"
    INCOMING_SCHEDULES ||--o{ INCOMING_SCHEDULE_CHANGES : "変更"
    INCOMING_SCHEDULES o|--o{ RECEIPTS : "任意連携"
    MODEL_VERSIONS ||--o{ MODEL_ACTIVATIONS : "採用"
    MODEL_VERSIONS ||--o{ FORECAST_RUNS : "実行時採用版"
    ACCOUNTS ||--o{ FORECAST_RUNS : "実行者"
    FORECAST_RUNS ||--|{ FORECAST_PRODUCT_RESULTS : "対象"
    PRODUCTS ||--o{ FORECAST_PRODUCT_RESULTS : "商品"
    FORECAST_PRODUCT_RESULTS ||--o{ FORECAST_DAILY_VALUES : "日別値"
```

全体図はv1.0.0までの候補構成。孤立して表示される店舗設定は単一店舗の設定であり、商品への店舗FKは設けない。補助参照は省略する。

### 5.6 認証・初期設定・商品管理ER図

```mermaid
erDiagram
    ACCOUNTS {
        bigint id PK
    }
    SESSIONS {
        bigint id PK
    }
    STORE_SETTINGS {
        bigint id PK
    }
    CATEGORIES {
        bigint id PK
    }
    PRODUCTS {
        bigint id PK
    }
    INVENTORIES {
        bigint product_id PK,FK
    }
    ACCOUNTS ||--o{ SESSIONS : "認証"
    CATEGORIES ||--o{ PRODUCTS : "分類"
    PRODUCTS ||--o| INVENTORIES : "現在庫"
```

アカウントは事前作成とし、公開登録・RBAC用テーブルは設けない。セッション表はサーバー側失効を実現する候補であり、Phase 2-Eと整合させる。商品は必ず1カテゴリに属する。商品に現在庫行がない状態を未初期化とする案を採用し、初期登録時に行と初期履歴を同時作成する。店舗開始日は初期在庫または販売実績登録後に変更しない。

### 5.7 在庫・入荷実績ER図

```mermaid
erDiagram
    PRODUCTS {
        bigint id PK
    }
    INVENTORIES {
        bigint product_id PK,FK
    }
    INVENTORY_MOVEMENTS {
        bigint id PK
    }
    RECEIPTS {
        bigint id PK
    }
    RECEIPT_CORRECTIONS {
        bigint id PK
    }
    PRODUCTS ||--o| INVENTORIES : "現在庫"
    PRODUCTS ||--o{ INVENTORY_MOVEMENTS : "変動"
    PRODUCTS ||--o{ RECEIPTS : "入荷"
    RECEIPTS ||--o{ RECEIPT_CORRECTIONS : "訂正"
```

現在庫は商品単位で1行以下。商品別開始日と初期化済み0を保持する。入荷実績は元の数量・仕入単価・業務日を保持し、訂正は別行として追記する。有効数量は元実績と訂正履歴に整合させる。履歴の前後数量は業務日順ではなく商品単位の処理確定順で管理する（BRL-055、BRL-058）。履歴順序の採番は第7章・第12章で定義する。

### 5.8 販売実績・CSV管理ER図

```mermaid
erDiagram
    ACCOUNTS {
        bigint id PK
    }
    CSV_PREVIEWS {
        bigint id PK
    }
    CSV_PREVIEW_ROWS {
        bigint id PK
    }
    CSV_IMPORTS {
        bigint id PK
    }
    PRODUCTS {
        bigint id PK
    }
    SALES {
        bigint id PK
    }
    SALE_CORRECTIONS {
        bigint id PK
    }
    PRODUCTS ||--o{ SALES : "販売"
    SALES ||--o{ SALE_CORRECTIONS : "訂正"
    ACCOUNTS ||--o{ CSV_PREVIEWS : "所有"
    CSV_PREVIEWS ||--o{ CSV_PREVIEW_ROWS : "検証行"
    ACCOUNTS ||--o{ CSV_IMPORTS : "確定"
    CSV_IMPORTS ||--o{ SALES : "登録元"
```

販売実績は商品・販売日の組で一意とし、通常・過去・取消で分割しない。元実績と有効値を分け、訂正・取消・取消解除は履歴に追記する。通常販売のみ在庫差分を反映する。CSV確定時は検証済み内容を再検証し全件を原子的に登録する。成功履歴には登録時点の集計を保持し、失敗履歴はロールバックと分離する（FR-035）。検証・プレビュー・確認取消は確定履歴の対象外。元CSVの恒久保存は必須としない。

### 5.9 需要予測・モデル管理ER図

```mermaid
erDiagram
    ACCOUNTS {
        bigint id PK
    }
    PRODUCTS {
        bigint id PK
    }
    MODEL_VERSIONS {
        bigint id PK
    }
    MODEL_ACTIVATIONS {
        bigint id PK
    }
    FORECAST_RUNS {
        bigint id PK
    }
    FORECAST_PRODUCT_RESULTS {
        bigint id PK
    }
    FORECAST_DAILY_VALUES {
        bigint id PK
    }
    MODEL_VERSIONS ||--o{ MODEL_ACTIVATIONS : "採用"
    MODEL_VERSIONS ||--o{ FORECAST_RUNS : "実行時採用版"
    ACCOUNTS ||--o{ FORECAST_RUNS : "実行者"
    FORECAST_RUNS ||--|{ FORECAST_PRODUCT_RESULTS : "対象"
    PRODUCTS ||--o{ FORECAST_PRODUCT_RESULTS : "商品"
    FORECAST_PRODUCT_RESULTS ||--o{ FORECAST_DAILY_VALUES : "日別値"
```

実行受理時に対象商品集合と採用モデル版を固定し、商品別結果行を作成する。未処理は内部状態として成功・予測不可・失敗と区別する。成功時は基準日翌日から14日分の有限非負値を原子的に保存する。商品別結果には実際に使用した方式（代替方式を含む場合はその識別情報）、入力範囲・入力識別情報を保持する。入力変更検知は商品別販売データの改訂情報または入力指紋を候補とし、登録・訂正・取消・解除および欠損から登録への変化を検知できることを条件とする。実行中の変更も検出する。具体的方式は第7.11節で決定する。実行状態と有効性は別概念であり、基準日・入力・モデル採用状態・商品状態から有効性を判定する。モデルの切り戻しで旧結果を自動再有効化しない。

### 5.10 発注支援・入荷予定ER図

```mermaid
erDiagram
    PRODUCTS {
        bigint id PK
    }
    PRODUCT_ORDER_SETTINGS {
        bigint product_id PK,FK
    }
    INCOMING_SCHEDULES {
        bigint id PK
    }
    INCOMING_SCHEDULE_CHANGES {
        bigint id PK
    }
    RECEIPTS {
        bigint id PK
    }
    RECEIPT_CORRECTIONS {
        bigint id PK
    }
    PRODUCTS ||--o{ RECEIPTS : "入荷"
    RECEIPTS ||--o{ RECEIPT_CORRECTIONS : "訂正"
    PRODUCTS ||--o| PRODUCT_ORDER_SETTINGS : "発注条件"
    PRODUCTS ||--o{ INCOMING_SCHEDULES : "入荷予定"
    INCOMING_SCHEDULES ||--o{ INCOMING_SCHEDULE_CHANGES : "変更"
    INCOMING_SCHEDULES o|--o{ RECEIPTS : "任意連携"
```

発注条件は商品ごとに0または1行とする。未設定を0として扱わない。入荷予定は外部発注後の記録であり、発注提案との必須関連は設けない。同一商品・予定日の複数予定を許容する。入荷実績から予定への関連は任意かつ登録後不変とする。予定の有効入荷数量は関連実績の有効数量の合計と整合させる。未取消では予定数量＝有効入荷数量＋未入荷数量、取消済みでは予定数量＝有効入荷数量＋取消数量とする。状態・遅延は業務事実とJST業務日から導出する。取消済み予定に関連する入荷訂正は通常操作では禁止する。予定変更・取消履歴の追加は追跡性を高める設計判断であり、入荷訂正による状態再判定は入荷訂正履歴からも追跡できるようにする。

## 6. テーブル一覧

### 6.1 テーブル分類

第5.2節の領域に従って分類する。第6.2節をテーブルID・物理名・導入リリースの正本とする。以下は論理設計時点の候補であり、個別定義で変更する場合はIDを再利用せず、関連図と一覧を同時更新する。

### 6.2 テーブル一覧

| テーブルID | 物理名                      | 論理名            | 分類     | 導入リリース | 責務                                             |
| ---------- | --------------------------- | ----------------- | -------- | ------------ | ------------------------------------------------ |
| TBL-001    | `accounts`                  | アカウント        | 認証     | v0.1.0       | 事前作成アカウント、資格情報・無効化             |
| TBL-002    | `sessions`                  | セッション        | 認証     | v0.1.0       | サーバー側失効・期限管理（方式は2-Eで確定）      |
| TBL-003    | `store_settings`            | 店舗設定          | 初期設定 | v0.1.0       | 単一店舗の管理開始日                             |
| TBL-004    | `categories`                | カテゴリ          | 商品     | v0.1.0       | 一意なカテゴリ名                                 |
| TBL-005    | `products`                  | 商品              | 商品     | v0.1.0       | 不変の商品コード、価格、取扱状態                 |
| TBL-006    | `inventories`               | 現在庫            | 在庫     | v0.1.0       | 初期化状態、商品別開始日、現在庫、履歴順序       |
| TBL-007    | `inventory_movements`       | 在庫変動履歴      | 在庫     | v0.1.0       | 符号付き差分、前後数量、業務日、処理順序、発生元 |
| TBL-008    | `receipts`                  | 入荷実績          | 在庫     | v0.1.0       | 元の入荷数量・実際の仕入単価、有効数量           |
| TBL-009    | `receipt_corrections`       | 入荷訂正          | 在庫     | v0.1.0       | 訂正前後の数量、理由、元実績                     |
| TBL-010    | `sales`                     | 販売実績          | 販売     | v0.1.0       | 商品・販売日一意、元の数量・金額、有効値・状態   |
| TBL-011    | `sale_corrections`          | 販売訂正          | 販売     | v0.1.0       | 訂正・取消・取消解除の前後値と理由               |
| TBL-012    | `csv_previews`              | CSV検証プレビュー | CSV      | v0.1.0       | 所有者、登録区分、検証結果、期限                 |
| TBL-013    | `csv_preview_rows`          | CSV検証行         | CSV      | v0.1.0       | 元の行順、検証済み入力、エラー情報               |
| TBL-014    | `csv_imports`               | CSV登録履歴       | CSV      | v0.1.0       | 確定操作の成功・失敗、登録時点の集計             |
| TBL-015    | `operations`                | 操作結果          | 共通     | v0.1.0       | 操作ID、主体、内容識別、確定結果                 |
| TBL-016    | `product_order_settings`    | 商品発注条件      | 発注支援 | v1.0.0       | リードタイム、安全在庫、発注見直し間隔           |
| TBL-017    | `incoming_schedules`        | 入荷予定          | 入荷予定 | v1.0.0       | 発注日、予定日、予定数量、取消情報               |
| TBL-018    | `incoming_schedule_changes` | 入荷予定変更履歴  | 入荷予定 | v1.0.0       | 変更・取消の前後値、理由                         |
| TBL-019    | `model_versions`            | モデル版          | モデル   | v1.0.0       | 方式、成果物、学習条件、採用情報                 |
| TBL-020    | `model_activations`         | モデル採用履歴    | モデル   | v1.0.0       | 採用・切り戻しの履歴                             |
| TBL-021    | `forecast_runs`             | 予測実行          | 需要予測 | v1.0.0       | 基準日、実行状態、対象、実行者、モデル版         |
| TBL-022    | `forecast_product_results`  | 商品別予測結果    | 需要予測 | v1.0.0       | 商品別状態、入力識別、充足性、理由、使用方式     |
| TBL-023    | `forecast_daily_values`     | 日別予測値        | 需要予測 | v1.0.0       | 商品別結果に属する14日分の値                     |

### 6.3 リリース別テーブル構成

| リリース | 新規テーブル | 累計 |
| -------- | -----------: | ---: |
| v0.1.0   |           15 |   15 |
| v1.0.0   |            8 |   23 |

v0.1.0はTBL-001〜TBL-015、v1.0.0はTBL-016〜TBL-023を追加する。v1では入荷実績への任意の予定参照、予測入力変更検知に必要な情報等を既存表へ追加する可能性がある。v0.1.0の表から未導入表へのFKを作成しない。既存入荷実績の予定参照は移行時NULLとし、過去実績を自動で予定に関連付けない。セッション方式、操作結果保持、予測入力識別、発注根拠保存の詳細によって構成を見直す場合は第17章に記録する。

## 7. 個別テーブル定義

### 7.1 個別テーブルの共通記述形式

第4.13節に従い、各表の目的、導入リリース、関連要件・画面・コンポーネント、カラム、制約、索引、更新方針を記載する。NULL許容のNoはNOT NULL、YesはNULL許容、デフォルトの「なし」は明示的な値の指定が必要であることを表す。IDENTITYはBIGINT GENERATED ALWAYS AS IDENTITYを表す。共有主キーにはIDENTITYを付与しない。日時のDEFAULT CURRENT_TIMESTAMPはトランザクション開始時点を表し、実際の処理時点が必要な場合はサーバーから明示的に指定する。

以下の制約は論理的なDDL設計であり、実行済みSQLではない。PK・UNIQUEが生成する索引を重複作成しない。FKは特記しない限りON DELETE RESTRICT / ON UPDATE RESTRICTとする。CHECK式は行内制約に限定し、他表や現在時刻に依存する条件はアプリケーションサービスで検証する。更新競合を検出する表ではversionを1から開始し、更新成功時に加算する。詳細なロック順序は第12章で定義する。

### 7.2 認証関連テーブル

#### 7.2.1 TBL-001：accounts（アカウント）

| 項目           | 内容                                                        |
| -------------- | ----------------------------------------------------------- |
| 目的           | 事前作成済み利用者の認証情報と有効状態の管理                |
| 対象リリース   | v0.1.0                                                      |
| 関連要件       | FR-001〜FR-004、BRL-045、NFR-019〜NFR-021、NFR-026、NFR-028 |
| 関連画面・設計 | SCR-001、CMP-003、DF-001                                    |
| 関連テーブル   | TBL-002、操作者を参照する業務表                             |

| カラム名               | 論理名             | データ型     | NULL許容 | デフォルト        | 制約・説明                                       |
| ---------------------- | ------------------ | ------------ | -------- | ----------------- | ------------------------------------------------ |
| id                     | アカウントID       | BIGINT       | No       | IDENTITY          | PK                                               |
| email                  | メールアドレス     | VARCHAR(254) | No       | なし              | 正規化済みログイン識別子、UNIQUE                 |
| password_hash          | パスワードハッシュ | TEXT         | No       | なし              | ソルト・方式・パラメータを含む符号化文字列を想定 |
| is_active              | 有効状態           | BOOLEAN      | No       | TRUE              | 無効時は認証不可                                 |
| created_at             | 作成日時           | TIMESTAMPTZ  | No       | CURRENT_TIMESTAMP | 作成時点                                         |
| updated_at             | 更新日時           | TIMESTAMPTZ  | No       | CURRENT_TIMESTAMP | 更新時に明示設定                                 |
| credentials_changed_at | 認証情報変更日時   | TIMESTAMPTZ  | No       | CURRENT_TIMESTAMP | 作成時にも設定                                   |
| version                | 更新版             | BIGINT       | No       | 1                 | 競合検出                                         |

| 制約名                             | 種別   | 対象・条件                           |
| ---------------------------------- | ------ | ------------------------------------ |
| pk_accounts                        | PK     | id                                   |
| uq_accounts_email                  | UNIQUE | email                                |
| ck_accounts_email_nonempty         | CHECK  | char_length(email) BETWEEN 1 AND 254 |
| ck_accounts_password_hash_nonempty | CHECK  | char_length(password_hash) > 0       |
| ck_accounts_version                | CHECK  | version >= 1                         |

メールアドレスは前後空白を除去し、ログイン識別子として大文字小文字を区別しない正規化を基本案とする。254文字上限、国際化アドレスの扱い、正規化規則はPhase 2-Eで確定する。アカウント作成とログインで同一規則を使用する。UNIQUEは正規化後の値に適用する。形式検証はアプリケーションで行う。

パスワードは平文・復号可能な形式で保存しない。最小15文字、少なくとも64文字を許容し、無断切り詰めを行わない。ハッシュ方式・パラメータ・最大入力長はPhase 2-Eで確定する。ハッシュはAPIレスポンス、通常ログ、画面に出力しない。一般利用者向け登録・再設定・RBACは設けない。

アカウントは運用手順で作成・無効化し、通常操作で物理削除しない。無効化・認証情報変更と既存セッション失効は同一トランザクションで行う。再有効化しても失効済みセッションを復活させない。認証失敗時は不存在・不一致・無効化を区別して外部に通知しない。公開デモは通常環境とDB・認証情報を分離する。メールアドレスの一意索引以外の検索索引は第9章で判断する。

#### 7.2.2 TBL-002：sessions（セッション）

| 項目           | 内容                                               |
| -------------- | -------------------------------------------------- |
| 目的           | サーバー側で期限と失効を検証可能な認証状態の管理   |
| 対象リリース   | v0.1.0                                             |
| 関連要件       | FR-001〜FR-004、NFR-019、NFR-021、NFR-024、NFR-026 |
| 関連画面・設計 | SCR-001、共通ヘッダー、CMP-003、DF-001             |
| 関連テーブル   | TBL-001                                            |

不透明な高エントロピーのセッショントークンとサーバー側保存を基本案とする。ブラウザに渡す秘密値そのものはDBに保存せず、照合用ダイジェストを保存する。認証方式の正式決定はPhase 2-Eとする。

| カラム名            | 論理名           | データ型    | NULL許容 | デフォルト | 制約・説明                                |
| ------------------- | ---------------- | ----------- | -------- | ---------- | ----------------------------------------- |
| id                  | セッションID     | BIGINT      | No       | IDENTITY   | PK、秘密値ではない                        |
| account_id          | アカウントID     | BIGINT      | No       | なし       | FK accounts.id                            |
| token_digest        | トークン照合値   | BYTEA       | No       | なし       | UNIQUE、SHA-256相当32バイトを基本案とする |
| created_at          | 認証開始日時     | TIMESTAMPTZ | No       | なし       | 認証成功時点                              |
| last_activity_at    | 最終有効操作日時 | TIMESTAMPTZ | No       | なし       | 初期値はcreated_atと同じ                  |
| absolute_expires_at | 絶対期限         | TIMESTAMPTZ | No       | なし       | 開始から12時間                            |
| revoked_at          | 失効日時         | TIMESTAMPTZ | Yes      | NULL       | NULLは明示失効なし                        |

| 制約名                      | 種別   | 対象・条件                                                                |
| --------------------------- | ------ | ------------------------------------------------------------------------- |
| pk_sessions                 | PK     | id                                                                        |
| fk_sessions_account_id      | FK     | account_id → accounts.id                                                  |
| uq_sessions_token_digest    | UNIQUE | token_digest                                                              |
| ck_sessions_digest_length   | CHECK  | octet_length(token_digest) = 32（方式確定時に再確認）                     |
| ck_sessions_absolute_expiry | CHECK  | absolute_expires_at = created_at + INTERVAL '12 hours'                    |
| ck_sessions_activity        | CHECK  | last_activity_at >= created_at AND last_activity_at < absolute_expires_at |
| ck_sessions_revoked_at      | CHECK  | revoked_at IS NULL OR revoked_at >= created_at                            |

認証時にはアカウントが有効、revoked_atがNULL、現在時点がabsolute_expires_at未満、かつlast_activity_atから30分未満であることをすべて確認する。期限到達時点で拒否する。バックグラウンド通信のみではlast_activity_atを更新しない。失効済み・期限切れの行を更新して延命しない。並行する操作で最終操作時点が逆行しないようにする。認証情報変更・無効化・ログアウトと認証処理の競合を考慮し、アカウント行とセッション行のロック順序を第12章・Phase 2-Eで定義する。既に受理済みの業務処理の継続条件は各機能の仕様に従う。

索引候補はix_sessions_account_id（アカウント単位の失効）、ix_sessions_absolute_expires_at（期限切れ整理）とする。期限切れ・失効済みセッションは保持方針に従い削除できるが、業務履歴はセッション行の存在に依存させない。トークンの生成・ダイジェスト方式、Cookie、CSRF、更新頻度、削除周期はPhase 2-Eおよび第13章へ引き継ぐ。

### 7.3 初期設定関連テーブル

#### 7.3.1 TBL-003：store_settings（店舗設定）

| 項目           | 内容                                                                |
| -------------- | ------------------------------------------------------------------- |
| 目的           | 単一店舗の在庫管理開始日を管理                                      |
| 対象リリース   | v0.1.0                                                              |
| 関連要件       | FR-005、FR-006、FR-018、BRL-001、BRL-040、BRL-049〜BRL-051、CFR-004 |
| 関連画面・設計 | SCR-002、SCR-010、CMP-004、DF-001                                   |
| 関連テーブル   | TBL-001、TBL-005、TBL-006、TBL-010（業務上の参照）                  |

| カラム名   | 論理名             | データ型    | NULL許容 | デフォルト        | 制約・説明                           |
| ---------- | ------------------ | ----------- | -------- | ----------------- | ------------------------------------ |
| id         | 固定設定ID         | BIGINT      | No       | 1                 | PK、固定値1、IDENTITYなし            |
| start_date | 店舗在庫管理開始日 | DATE        | Yes      | NULL              | 未設定時のみNULL                     |
| created_at | 作成日時           | TIMESTAMPTZ | No       | CURRENT_TIMESTAMP | 初期行作成時点                       |
| updated_at | 更新日時           | TIMESTAMPTZ | No       | CURRENT_TIMESTAMP | 更新時に明示設定                     |
| updated_by | 更新者             | BIGINT      | Yes      | NULL              | FK accounts.id、初期行のみNULLを許容 |
| version    | 更新版             | BIGINT      | No       | 1                 | 競合検出                             |

| 制約名                       | 種別  | 対象・条件                                   |
| ---------------------------- | ----- | -------------------------------------------- |
| pk_store_settings            | PK    | id                                           |
| fk_store_settings_updated_by | FK    | updated_by → accounts.id                     |
| ck_store_settings_singleton  | CHECK | id = 1                                       |
| ck_store_settings_version    | CHECK | version >= 1                                 |
| ck_store_settings_set_by     | CHECK | start_date IS NULL OR updated_by IS NOT NULL |

マイグレーションでid=1、start_date=NULLの初期行を作成する。PKとCHECKは最大1行を保証するが、行の存在自体は初期データ管理と削除禁止で保証する。行が存在しない場合は未設定ではなく構成異常として扱う。店舗IDを全業務表に追加しない。

設定・変更時はJST当日以前の有限な日付を検証する。初期在庫（数量0を含む）または販売実績（取消済みを含む）が1件でも存在する場合は変更を拒否する。設定済みの日付をNULLへ戻す通常操作は提供しない。設定変更と初期在庫・販売登録は同じ設定行をロックする規約に従い、最新条件を確認する。商品別開始日はinventories側で保持する。カテゴリ・商品登録は店舗開始日未設定でも許可する。

初期設定状態は保存せず、start_dateと取扱中の商品・現在庫行の存在から導出する。未設定はstart_dateがNULL、設定作業中は設定済みで取扱中の商品が0件または未初期化商品あり、設定完了は設定済みかつ取扱中の商品が1件以上あり全件初期化済みとする。数量0も初期化済みである。停止商品は集計対象外。取得失敗を正常な0件に変換しない。追加索引は不要とする。

### 7.4 カテゴリ・商品関連テーブル

#### 7.4.1 TBL-004：categories（カテゴリ）

| 項目           | 内容                                               |
| -------------- | -------------------------------------------------- |
| 目的           | 商品の単一階層分類を管理                           |
| 対象リリース   | v0.1.0                                             |
| 関連要件       | FR-007〜FR-009、BRL-046、BRL-047、CFR-001〜CFR-004 |
| 関連画面・設計 | SCR-003、CMP-005、DF-002                           |
| 関連テーブル   | TBL-001、TBL-005                                   |

| カラム名    | 論理名     | データ型                | NULL許容 | デフォルト        | 制約・説明                           |
| ----------- | ---------- | ----------------------- | -------- | ----------------- | ------------------------------------ |
| id          | カテゴリID | BIGINT                  | No       | IDENTITY          | PK                                   |
| name        | カテゴリ名 | VARCHAR(50) COLLATE "C" | No       | なし              | 前後空白除去後の完全一致でUNIQUE     |
| description | 説明       | VARCHAR(200)            | Yes      | NULL              | 任意                                 |
| created_at  | 登録日時   | TIMESTAMPTZ             | No       | CURRENT_TIMESTAMP | 登録時点                             |
| updated_at  | 更新日時   | TIMESTAMPTZ             | No       | CURRENT_TIMESTAMP | 更新時に明示設定                     |
| created_by  | 登録者     | BIGINT                  | No       | なし              | FK accounts.id                       |
| updated_by  | 更新者     | BIGINT                  | No       | なし              | FK accounts.id、登録時は登録者と同じ |
| version     | 更新版     | BIGINT                  | No       | 1                 | 競合検出                             |

| 制約名                      | 種別   | 対象・条件                                                          |
| --------------------------- | ------ | ------------------------------------------------------------------- |
| pk_categories               | PK     | id                                                                  |
| uq_categories_name          | UNIQUE | name                                                                |
| fk_categories_created_by    | FK     | created_by → accounts.id                                            |
| fk_categories_updated_by    | FK     | updated_by → accounts.id                                            |
| ck_categories_name_nonempty | CHECK  | char_length(name) BETWEEN 1 AND 50 AND char_length(btrim(name)) > 0 |
| ck_categories_version       | CHECK  | version >= 1                                                        |

アプリケーションで前後の空白を除去し、空白のみを拒否する。btrimによるDB検証は補助であり、Unicode空白の全種類を処理するものではない。大文字小文字・全角半角・Unicode正規化による同一視は行わない。C照合順序を一意性の基本案とし、日本語の表示順序は別途決定する。名称変更は既存行の更新とし、所属商品のFKを変更しない。更新時はversionを照合する。階層、削除、統合は対象外。説明の未入力はNULLに統一する基本案とする。追加索引は第9章で判断する。

#### 7.4.2 TBL-005：products（商品）

| 項目           | 内容                                                                                                                       |
| -------------- | -------------------------------------------------------------------------------------------------------------------------- |
| 目的           | 商品コード、分類、現在のマスタ単価、取扱状態の管理                                                                         |
| 対象リリース   | v0.1.0                                                                                                                     |
| 関連要件       | FR-010〜FR-015、BRL-002、BRL-008、BRL-023、BRL-035、BRL-041、BRL-047、BRL-048、BRL-051、BRL-053、BRL-054、BRL-059、BRL-069 |
| 関連画面・設計 | SCR-004〜SCR-007、CMP-005、DF-002                                                                                          |
| 関連テーブル   | TBL-001、TBL-004、TBL-006〜TBL-008、TBL-010、v1.0.0のTBL-016、TBL-017、TBL-022                                             |

| カラム名        | 論理名       | データ型                | NULL許容 | デフォルト        | 制約・説明                                                    |
| --------------- | ------------ | ----------------------- | -------- | ----------------- | ------------------------------------------------------------- |
| id              | 商品ID       | BIGINT                  | No       | IDENTITY          | PK                                                            |
| product_code    | 商品コード   | VARCHAR(50) COLLATE "C" | No       | なし              | 大文字ASCII英数字・ハイフン・アンダースコア、UNIQUE、変更不可 |
| name            | 商品名       | VARCHAR(100)            | No       | なし              | 重複可                                                        |
| category_id     | カテゴリID   | BIGINT                  | No       | なし              | FK categories.id                                              |
| selling_price   | 販売単価     | INTEGER                 | No       | なし              | 0〜999999円                                                   |
| cost_price      | 仕入単価     | INTEGER                 | No       | なし              | 0〜999999円                                                   |
| description     | 商品説明     | VARCHAR(500)            | Yes      | NULL              | 任意                                                          |
| status          | 取扱状態     | VARCHAR(16)             | No       | 'active'          | active / discontinued                                         |
| discontinued_at | 取扱停止日時 | TIMESTAMPTZ             | Yes      | NULL              | 停止時のみ必須                                                |
| discontinued_by | 取扱停止者   | BIGINT                  | Yes      | NULL              | FK accounts.id、停止時のみ必須                                |
| created_at      | 登録日時     | TIMESTAMPTZ             | No       | CURRENT_TIMESTAMP | 登録時点                                                      |
| updated_at      | 更新日時     | TIMESTAMPTZ             | No       | CURRENT_TIMESTAMP | 更新時に明示設定                                              |
| created_by      | 登録者       | BIGINT                  | No       | なし              | FK accounts.id                                                |
| updated_by      | 更新者       | BIGINT                  | No       | なし              | FK accounts.id、登録時は登録者と同じ                          |
| version         | 更新版       | BIGINT                  | No       | 1                 | 競合検出                                                      |

| 制約名                      | 種別   | 対象・条件                                                                                                                                                               |
| --------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| pk_products                 | PK     | id                                                                                                                                                                       |
| uq_products_product_code    | UNIQUE | product_code（停止状態を含む全行）                                                                                                                                       |
| fk_products_category_id     | FK     | category_id → categories.id                                                                                                                                              |
| fk_products_created_by      | FK     | created_by → accounts.id                                                                                                                                                 |
| fk_products_updated_by      | FK     | updated_by → accounts.id                                                                                                                                                 |
| fk_products_discontinued_by | FK     | discontinued_by → accounts.id                                                                                                                                            |
| ck_products_code_format     | CHECK  | product*code ~ '^[A-Z0-9*-]{1,50}$'                                                                                                                                      |
| ck_products_name_nonempty   | CHECK  | char_length(name) BETWEEN 1 AND 100 AND char_length(btrim(name)) > 0                                                                                                     |
| ck_products_selling_price   | CHECK  | selling_price BETWEEN 0 AND 999999                                                                                                                                       |
| ck_products_cost_price      | CHECK  | cost_price BETWEEN 0 AND 999999                                                                                                                                          |
| ck_products_status          | CHECK  | status IN ('active', 'discontinued')                                                                                                                                     |
| ck_products_discontinued    | CHECK  | (status = 'active' AND discontinued_at IS NULL AND discontinued_by IS NULL) OR (status = 'discontinued' AND discontinued_at IS NOT NULL AND discontinued_by IS NOT NULL) |
| ck_products_version         | CHECK  | version >= 1                                                                                                                                                             |

商品コードは前後空白除去・ASCII形式検証・英字大文字化を行って保存する。商品名は前後空白除去後に検証する。商品コード・IDは通常更新対象から除外し、再利用・物理削除を禁止する。UNIQUEは重複を防ぐが変更そのものを禁止する制約ではないため、更新経路の制限とテストで不変性を保証する。商品登録時は現在庫行や在庫変動履歴を作成しない。商品別開始日と初期化状態はTBL-006の存在・属性から取得する。

販売単価が仕入単価未満でも許可する。マスタ価格変更は既存販売金額・入荷時仕入単価に遡及しない。概算在庫金額のみ現在の仕入単価で再計算する。停止商品も基本情報編集を許容する。取扱停止時はversionと最新の在庫状態を確認し、未初期化または数量0の場合のみ許可する。v1.0.0では有効な未入荷数量が残っていないことも確認する。停止による在庫強制変更は行わない。商品行を共通の排他対象とし、初期化・通常販売・入荷・調整・停止・関連予定更新の競合を防ぐ。詳細は第12章で定義する。停止後の初期登録・通常業務・取扱再開は許可せず、初期化済み停止商品の過去販売登録や許容される訂正は既存要件に従う。

索引候補はix_products_category_id、必要に応じstatusとの複合索引とする。商品コード・商品名の部分一致OR検索は英字の大文字小文字を区別せず、入力をリテラルとして扱う。カテゴリ・状態などのフィルタとはANDで組み合わせる。部分一致検索に通常のB-treeが常に有効とはみなさず、500商品規模での性能を測定して第9章で追加索引を判断する。発注条件はv1.0.0でTBL-016に追加し、商品表に未使用の発注条件カラムを先行導入しない。

### 7.5 在庫関連テーブル

#### 7.5.1 TBL-006：inventories（現在庫）

| 項目           | 内容                                                                                                                     |
| -------------- | ------------------------------------------------------------------------------------------------------------------------ |
| 目的           | 商品別の初期化状態、管理開始日、現在庫および履歴順序の管理                                                               |
| 対象リリース   | v0.1.0                                                                                                                   |
| 関連要件       | FR-016〜FR-022、FR-029、FR-033、BRL-003、BRL-025、BRL-028、BRL-030〜BRL-034、BRL-050〜BRL-052、BRL-058、CFR-002〜CFR-004 |
| 関連画面・設計 | SCR-008〜SCR-013、CMP-006、DF-002、DF-003                                                                                |
| 関連テーブル   | TBL-001、TBL-003、TBL-005、TBL-007〜TBL-011                                                                              |

| カラム名         | 論理名             | データ型    | NULL許容 | デフォルト | 制約・説明                       |
| ---------------- | ------------------ | ----------- | -------- | ---------- | -------------------------------- |
| product_id       | 商品ID             | BIGINT      | No       | なし       | PK、FK products.id、IDENTITYなし |
| start_date       | 商品在庫管理開始日 | DATE        | No       | なし       | 初期化後変更不可                 |
| quantity         | 現在庫数量         | BIGINT      | No       | なし       | 非負整数                         |
| last_movement_no | 最終変動連番       | BIGINT      | No       | 1          | 商品単位、初期履歴は1            |
| created_at       | 初期登録日時       | TIMESTAMPTZ | No       | なし       | 初期化時点                       |
| created_by       | 初期登録者         | BIGINT      | No       | なし       | FK accounts.id                   |
| updated_at       | 最終更新日時       | TIMESTAMPTZ | No       | なし       | 変動処理時点                     |
| updated_by       | 最終更新者         | BIGINT      | No       | なし       | FK accounts.id                   |
| version          | 更新版             | BIGINT      | No       | 1          | 競合検出                         |

| 制約名                     | 種別  | 対象・条件               |
| -------------------------- | ----- | ------------------------ |
| pk_inventories             | PK    | product_id               |
| fk_inventories_product_id  | FK    | product_id → products.id |
| fk_inventories_created_by  | FK    | created_by → accounts.id |
| fk_inventories_updated_by  | FK    | updated_by → accounts.id |
| ck_inventories_quantity    | CHECK | quantity >= 0            |
| ck_inventories_start_date  | CHECK | isfinite(start_date)     |
| ck_inventories_movement_no | CHECK | last_movement_no >= 1    |
| ck_inventories_version     | CHECK | version >= 1             |

現在庫行が存在しない場合は未初期化であり、数量0とは異なる。初期化時は店舗設定行と商品行を排他対象とし、店舗開始日設定済み、取扱中、現在庫行なし、店舗開始日 <= 商品開始日 <= JST当日を再検証する。現在庫行と連番1の初期履歴を同一トランザクションで作成する。初期数量・備考の正本は初期履歴とし、現在庫行に重複保持しない。初期化後に開始日を変更せず、初期数量の誤りは調整で扱う。

現在庫更新はCMP-006の共通処理を経由し、商品行・現在庫行を排他した状態で最新数量を取得する。非ゼロ差分ごとにlast_movement_noとversionを1加算し、前後数量・連番を持つ履歴を同じトランザクションで追加する。初期化以外の差分0は現在庫・変動履歴を更新しない。現在庫を直接編集・削除する通常経路は設けない。停止商品も行を保持する。最新履歴のquantity_afterと現在庫数量、最新連番とlast_movement_noが一致することを保証する。連番は商品単位の確定処理順を表し、全商品共通のコミット順ではない。ロールバック時は連番更新も取り消す。

在庫一覧はproductsを起点に現在庫をLEFT JOINし、未初期化商品も取得する。概算在庫金額は現在庫数量×現在の商品仕入単価をNUMERICに拡張して計算し、未初期化は算出不可とする。PK以外の索引は第9章で判断する。数量の業務上限はFR-TBD-008に従い第8章で確定し、加減算前に範囲超過を検査する。

### 7.6 在庫変動履歴関連テーブル

#### 7.6.1 TBL-007：inventory_movements（在庫変動履歴）

| 項目           | 内容                                                                                                                                              |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| 目的           | 在庫変動の根拠、符号付き差分、処理順序、前後数量を追記専用で保持                                                                                  |
| 対象リリース   | v0.1.0                                                                                                                                            |
| 関連要件       | FR-018〜FR-021、FR-023〜FR-025、FR-029、FR-033、BRL-004、BRL-013、BRL-018、BRL-025、BRL-055、BRL-057〜BRL-059、BRL-062〜BRL-063、CFR-002〜CFR-004 |
| 関連画面・設計 | SCR-010〜SCR-015、SCR-017〜SCR-018、CMP-006〜CMP-008、DF-002、DF-003                                                                              |
| 関連テーブル   | TBL-001、TBL-005、TBL-006、TBL-008〜TBL-011、TBL-015                                                                                              |

| カラム名              | 論理名         | データ型     | NULL許容 | デフォルト | 制約・説明                               |
| --------------------- | -------------- | ------------ | -------- | ---------- | ---------------------------------------- |
| id                    | 履歴ID         | BIGINT       | No       | IDENTITY   | PK                                       |
| product_id            | 商品ID         | BIGINT       | No       | なし       | FK inventories.product_id                |
| movement_no           | 商品別変動連番 | BIGINT       | No       | なし       | 商品内で一意                             |
| movement_type         | 変動種別       | VARCHAR(32)  | No       | なし       | 下記コード                               |
| business_date         | 業務日         | DATE         | No       | なし       | JST業務日                                |
| quantity_delta        | 変動数量       | BIGINT       | No       | なし       | 符号付き                                 |
| quantity_before       | 変動前数量     | BIGINT       | Yes      | NULL       | 初期登録のみNULL                         |
| quantity_after        | 変動後数量     | BIGINT       | No       | なし       | 非負                                     |
| receipt_id            | 入荷実績ID     | BIGINT       | Yes      | NULL       | FK receipts.id、入荷のみ                 |
| receipt_correction_id | 入荷訂正ID     | BIGINT       | Yes      | NULL       | FK receipt_corrections.id                |
| sale_id               | 販売実績ID     | BIGINT       | Yes      | NULL       | FK sales.id、通常販売のみ                |
| sale_correction_id    | 販売訂正ID     | BIGINT       | Yes      | NULL       | FK sale_corrections.id                   |
| adjustment_reason     | 調整理由区分   | VARCHAR(32)  | Yes      | NULL       | 調整のみ                                 |
| reason_detail         | 調整理由詳細   | VARCHAR(500) | Yes      | NULL       | 調整のみ必須                             |
| note                  | 備考           | VARCHAR(500) | Yes      | NULL       | 初期登録の備考、入荷備考は元実績から取得 |
| operation_id          | 操作記録ID     | BIGINT       | No       | なし       | FK operations.id（TBL-015の定義で確定）  |
| created_at            | 記録日時       | TIMESTAMPTZ  | No       | なし       | 処理時点、連番の代用不可                 |
| created_by            | 登録者         | BIGINT       | No       | なし       | FK accounts.id                           |

| 種別コード         | 表示名       | 差分   | 発生元                |
| ------------------ | ------------ | ------ | --------------------- |
| initial            | 初期在庫登録 | 0以上  | 履歴自体              |
| receipt            | 入荷         | 正     | receipt_id            |
| sale               | 販売         | 負     | sale_id               |
| adjustment_in      | 在庫増加調整 | 正     | 履歴自体              |
| adjustment_out     | 在庫減少調整 | 負     | 履歴自体              |
| receipt_correction | 入荷実績訂正 | 非ゼロ | receipt_correction_id |
| sale_correction    | 販売実績訂正 | 非ゼロ | sale_correction_id    |

| 制約名                                       | 種別   | 対象・条件                                                                                                            |
| -------------------------------------------- | ------ | --------------------------------------------------------------------------------------------------------------------- |
| pk_inventory_movements                       | PK     | id                                                                                                                    |
| fk_inventory_movements_product_id            | FK     | product_id → inventories.product_id                                                                                   |
| fk_inventory_movements_receipt_id            | FK     | receipt_id → receipts.id                                                                                              |
| fk_inventory_movements_receipt_correction_id | FK     | receipt_correction_id → receipt_corrections.id                                                                        |
| fk_inventory_movements_sale_id               | FK     | sale_id → sales.id                                                                                                    |
| fk_inventory_movements_sale_correction_id    | FK     | sale_correction_id → sale_corrections.id                                                                              |
| fk_inventory_movements_operation_id          | FK     | operation_id → operations.id                                                                                          |
| fk_inventory_movements_created_by            | FK     | created_by → accounts.id                                                                                              |
| uq_inventory_movements_product_no            | UNIQUE | (product_id, movement_no)                                                                                             |
| uq_inventory_movements_receipt_id            | UNIQUE | receipt_id                                                                                                            |
| uq_inventory_movements_receipt_correction_id | UNIQUE | receipt_correction_id                                                                                                 |
| uq_inventory_movements_sale_id               | UNIQUE | sale_id                                                                                                               |
| uq_inventory_movements_sale_correction_id    | UNIQUE | sale_correction_id                                                                                                    |
| ck_inventory_movements_no                    | CHECK  | movement_no >= 1                                                                                                      |
| ck_inventory_movements_date                  | CHECK  | isfinite(business_date)                                                                                               |
| ck_inventory_movements_type                  | CHECK  | movement_type IN ('initial','receipt','sale','adjustment_in','adjustment_out','receipt_correction','sale_correction') |
| ck_inventory_movements_quantities            | CHECK  | 下記数量整合条件                                                                                                      |
| ck_inventory_movements_source                | CHECK  | 下記発生元条件                                                                                                        |
| ck_inventory_movements_adjustment            | CHECK  | 下記調整理由条件                                                                                                      |

数量整合条件は以下の論理式とする。加算時の桁あふれを避けるためNUMERICへ拡張する。

```sql
quantity_after >= 0 AND (
  (movement_type = 'initial' AND movement_no = 1
   AND quantity_before IS NULL AND quantity_delta = quantity_after)
  OR
  (movement_type <> 'initial' AND movement_no > 1
   AND quantity_before IS NOT NULL AND quantity_before >= 0
   AND quantity_delta <> 0
   AND quantity_after::numeric = quantity_before::numeric + quantity_delta::numeric)
)
AND (movement_type NOT IN ('receipt','adjustment_in') OR quantity_delta > 0)
AND (movement_type NOT IN ('sale','adjustment_out') OR quantity_delta < 0)
```

発生元条件は、4種類の参照カラムについて種別に対応する1個だけをNOT NULLとし、初期登録・調整では全てNULLとするCHECKを定義する。各参照のUNIQUEは通常のNULL複数許容とする。これにより同一元実績・訂正に複数の変動履歴が付くことを防ぐ。発生元の商品一致、差分一致、必要な履歴が必ず存在することはFK・UNIQUE単独では保証できないため、同一ユースケース内で検証する。複合FKによる強化は第8章で検討する。過去販売や差分0の販売訂正には履歴を作成しない。operation_idは一括CSVで複数履歴が共有するため一意にしない。操作記録の保持期間は業務履歴のFKを壊さない方針で第7.15節・第13章と整合させる。

| 調整理由コード       | 表示名             | 許容方向 |
| -------------------- | ------------------ | -------- |
| stocktake_difference | 棚卸差異           | 両方向   |
| damage               | 破損               | 減少     |
| disposal             | 廃棄               | 減少     |
| loss                 | 紛失               | 減少     |
| return_to_stock      | 返品による在庫増加 | 増加     |
| initial_error        | 初期在庫登録誤り   | 両方向   |
| other                | その他             | 両方向   |

調整種別の場合はadjustment_reasonとreason_detailをNOT NULL相当のCHECKで必須とし、上記コード・方向の組合せ、char_length(btrim(reason_detail)) > 0を検証する。非調整種別では両カラムNULLとする。Unicode空白のみの拒否はアプリケーションでも実施する。訂正理由は各訂正表から参照し、重複保存しない。noteは初期登録以外NULLとする。初期登録の業務日は商品開始日、入荷は入荷日、調整は調整日、通常販売は販売日、訂正は訂正時のJST業務日とする。全て商品開始日以降かつJST当日以前を検証する。

履歴は追記専用とし、前後数量を後から再計算して上書きしない。商品別連番は現在庫行のロック下で採番する。過去日付の実績も処理確定順で追加する。表示の初期順はcreated_at DESC, id DESCとし、商品別の確定順を追跡する場合はmovement_noを使用する。両者は同一概念ではない。索引候補は(created_at, id)、(product_id, business_date, id)、(business_date, id)、必要に応じmovement_typeとの複合索引とする。登録日検索はJST日境界を時点に変換する。履歴の直接更新・削除は禁止し、DB権限による強化を第8章・Phase 2-Eで検討する。

### 7.7 入荷実績・入荷訂正関連テーブル

#### 7.7.1 TBL-008：receipts（入荷実績）

| 項目           | 内容                                                                                          |
| -------------- | --------------------------------------------------------------------------------------------- |
| 目的           | 元入荷の業務事実と最新有効数量を管理                                                          |
| 対象リリース   | v0.1.0、v1.0.0で予定参照を追加                                                                |
| 関連要件       | FR-019、FR-021、FR-024、FR-038、BRL-006、BRL-036、BRL-044、BRL-055〜BRL-059、BRL-074〜BRL-075 |
| 関連画面・設計 | SCR-011、SCR-013、SCR-015、CMP-006、CMP-014、DF-002、DF-007                                   |
| 関連テーブル   | TBL-001、TBL-006、TBL-007、TBL-009、TBL-015、v1のTBL-017                                      |

| カラム名             | 論理名         | データ型     | NULL許容 | デフォルト | 制約・説明                                 |
| -------------------- | -------------- | ------------ | -------- | ---------- | ------------------------------------------ |
| id                   | 入荷実績ID     | BIGINT       | No       | IDENTITY   | PK                                         |
| product_id           | 商品ID         | BIGINT       | No       | なし       | FK inventories.product_id                  |
| receipt_date         | 入荷日         | DATE         | No       | なし       | 元業務日、不変                             |
| original_quantity    | 元入荷数量     | BIGINT       | No       | なし       | 正整数、不変                               |
| effective_quantity   | 有効入荷数量   | BIGINT       | No       | なし       | 非負、訂正でのみ更新                       |
| unit_cost            | 入荷時仕入単価 | INTEGER      | No       | なし       | 0〜999999円、不変                          |
| note                 | 備考           | VARCHAR(500) | Yes      | NULL       | 元備考、不変                               |
| operation_id         | 登録操作記録ID | BIGINT       | No       | なし       | FK operations.id、UNIQUE                   |
| created_at           | 登録日時       | TIMESTAMPTZ  | No       | なし       | 不変                                       |
| created_by           | 登録者         | BIGINT       | No       | なし       | FK accounts.id                             |
| updated_at           | 有効値更新日時 | TIMESTAMPTZ  | No       | なし       | 訂正時更新                                 |
| updated_by           | 有効値更新者   | BIGINT       | No       | なし       | FK accounts.id                             |
| version              | 更新版         | BIGINT       | No       | 1          | 訂正成功時加算                             |
| incoming_schedule_id | 関連入荷予定ID | BIGINT       | Yes      | NULL       | v1のみ追加、FK incoming_schedules.id、不変 |

| 制約名                           | 種別   | 対象・条件                                             |
| -------------------------------- | ------ | ------------------------------------------------------ |
| pk_receipts                      | PK     | id                                                     |
| fk_receipts_product_id           | FK     | product_id → inventories.product_id                    |
| fk_receipts_operation_id         | FK     | operation_id → operations.id                           |
| fk_receipts_created_by           | FK     | created_by → accounts.id                               |
| fk_receipts_updated_by           | FK     | updated_by → accounts.id                               |
| uq_receipts_operation_id         | UNIQUE | operation_id                                           |
| ck_receipts_date                 | CHECK  | isfinite(receipt_date)                                 |
| ck_receipts_original_quantity    | CHECK  | original_quantity > 0                                  |
| ck_receipts_effective_quantity   | CHECK  | effective_quantity >= 0                                |
| ck_receipts_unit_cost            | CHECK  | unit_cost BETWEEN 0 AND 999999                         |
| ck_receipts_version              | CHECK  | version >= 1                                           |
| fk_receipts_incoming_schedule_id | FK     | incoming_schedule_id → incoming_schedules.id（v1のみ） |

登録時は取扱中・初期化済み、商品開始日以降かつJST当日以前の入荷日を検証する。effective_quantityはoriginal_quantityと同じ値を明示設定する。入荷時単価は現在マスタを初期候補とするが、保存する値は実際の入荷時単価としマスタへ反映しない。同一商品・日付・数量・単価の別入荷を許容し、これらの組にはUNIQUEを設けない。操作記録で再送を識別する。元実績のカラムは更新対象から除外し、有効値と更新情報のみ専用訂正処理で更新する。有効数量0は数量上の取消であり、物理削除しない。元数量を上限とする制約は設けない（増加訂正を許容）。

v1では対応予定を利用者が指定する。同一商品、未取消かつ入荷予定または一部入荷済み、入荷数量が未入荷数量以下であることをロック下で確認する。遅延予定でも実際の入荷を登録できる。予定日と入荷日は一致不要。対応予定がない場合はNULLを許容し、自動関連付けしない。既存行は移行時NULLとし、後から関連先を変更しない。予定の数量・状態と現在庫・実績・履歴・操作結果を原子的に整合させる。予定の物理設計と複合FKの要否は第7.14節で確定する。索引候補は(product_id, receipt_date, id)、v1のincoming_schedule_idとする。

#### 7.7.2 TBL-009：receipt_corrections（入荷訂正）

| 項目           | 内容                                                                                                    |
| -------------- | ------------------------------------------------------------------------------------------------------- |
| 目的           | 入荷数量の訂正前後、理由、順序を追記専用で管理                                                          |
| 対象リリース   | v0.1.0、v1.0.0で予定連携処理を拡張                                                                      |
| 関連要件       | FR-021、FR-024、FR-038、BRL-018、BRL-028、BRL-044、BRL-055、BRL-059、BRL-074、BRL-075、CFR-002〜CFR-004 |
| 関連画面・設計 | SCR-013、SCR-015、CMP-006、CMP-014、DF-002、DF-007                                                      |
| 関連テーブル   | TBL-001、TBL-007、TBL-008、TBL-015、v1のTBL-017                                                         |

| カラム名        | 論理名         | データ型     | NULL許容 | デフォルト | 制約・説明               |
| --------------- | -------------- | ------------ | -------- | ---------- | ------------------------ |
| id              | 訂正ID         | BIGINT       | No       | IDENTITY   | PK                       |
| receipt_id      | 元入荷実績ID   | BIGINT       | No       | なし       | FK receipts.id           |
| correction_no   | 訂正連番       | BIGINT       | No       | なし       | 元実績内で1から採番      |
| quantity_before | 訂正前有効数量 | BIGINT       | No       | なし       | 非負                     |
| quantity_after  | 訂正後有効数量 | BIGINT       | No       | なし       | 非負                     |
| reason          | 訂正理由       | VARCHAR(500) | No       | なし       | 1〜500文字               |
| business_date   | 訂正業務日     | DATE         | No       | なし       | 訂正時のJST当日          |
| operation_id    | 訂正操作記録ID | BIGINT       | No       | なし       | FK operations.id、UNIQUE |
| created_at      | 訂正日時       | TIMESTAMPTZ  | No       | なし       | 処理時点                 |
| created_by      | 訂正者         | BIGINT       | No       | なし       | FK accounts.id           |

| 制約名                              | 種別   | 対象・条件                                                                         |
| ----------------------------------- | ------ | ---------------------------------------------------------------------------------- |
| pk_receipt_corrections              | PK     | id                                                                                 |
| fk_receipt_corrections_receipt_id   | FK     | receipt_id → receipts.id                                                           |
| fk_receipt_corrections_operation_id | FK     | operation_id → operations.id                                                       |
| fk_receipt_corrections_created_by   | FK     | created_by → accounts.id                                                           |
| uq_receipt_corrections_receipt_no   | UNIQUE | (receipt_id, correction_no)                                                        |
| uq_receipt_corrections_operation_id | UNIQUE | operation_id                                                                       |
| ck_receipt_corrections_no           | CHECK  | correction_no >= 1                                                                 |
| ck_receipt_corrections_quantities   | CHECK  | quantity_before >= 0 AND quantity_after >= 0 AND quantity_before <> quantity_after |
| ck_receipt_corrections_reason       | CHECK  | char_length(btrim(reason)) > 0                                                     |
| ck_receipt_corrections_date         | CHECK  | isfinite(business_date)                                                            |

訂正差分はquantity_after - quantity_beforeで導出し、在庫変動履歴のquantity_deltaに保存する。元入荷行のversionは1から開始し訂正成功時のみ加算するため、訂正前versionをcorrection_noとして使用する。元入荷行をロックし、確認時のversionおよび現在庫のversionと最新状態を照合する。最新有効数量をquantity_beforeに設定し、同数量への訂正を拒否する。初回の訂正前数量はoriginal_quantity、2回目以降は直前訂正のquantity_afterと一致させる。訂正後有効数量は元入荷行のeffective_quantityへ反映する。訂正前後の入荷数量と在庫変動前後の数量は別の概念である。

訂正差分を現在庫へ加算し、負在庫・範囲超過を拒否する。停止商品は訂正後現在庫0の場合に限り許可する（現在庫0で非ゼロ差分を適用する通常の入荷数量訂正は成立しない）。元商品・入荷日・単価・予定参照は不変とする。誤った商品・日付・単価は可能な場合に数量0への訂正と正しい新規登録を別操作として実施する。自動補正や負在庫許容は行わない。

v1の予定連携済み実績は取消済み予定への通常訂正を拒否する。未取消予定では訂正後の関連有効入荷数量合計が0以上かつ予定数量以下となることを確認し、未入荷数量と状態を再判定する。完了から一部入荷済み・入荷予定へ戻ることを許容する。元実績の有効値更新、訂正行追加、現在庫更新、変動履歴追加、予定の整合、操作結果の確定を同一トランザクションで行う。再送は認証・操作内容照合後に既存確定結果を返し、新規操作としての競合・状態検証より先に判定する。訂正行は更新・削除しない。訂正履歴取得は(receipt_id, correction_no)の一意索引を利用する。

#### 7.7.3 在庫・入荷実績の整合性例

以下は架空の商品についての例である。業務日順ではなく確定処理順に記載する。

| 連番 | 操作      | 差分 | 変動前 | 変動後 | 有効入荷数量 |
| ---: | --------- | ---: | -----: | -----: | -----------: |
|    1 | 初期登録  |    0 |   NULL |      0 |     該当なし |
|    2 | 入荷      |  +20 |      0 |     20 |           20 |
|    3 | 通常販売  |   -5 |     20 |     15 |           20 |
|    4 | 入荷訂正1 |   -2 |     15 |     13 |           18 |
|    5 | 入荷訂正2 |   +3 |     13 |     16 |           21 |

元入荷数量20は変更しない。訂正差分は18-20=-2、21-18=+3であり、2回目に元数量20を基準にしない。最終現在庫16、最終連番5、有効入荷数量21となる。各履歴の前後数量は後続訂正によって変化しない。

#### 7.7.4 後続設計への引き継ぎ

TBL-010・TBL-011の販売発生元FK、TBL-015の操作記録FK、v1のTBL-017へのFKは参照先の個別定義時に整合を確認する。循環FKを避けるため、元実績から履歴への逆向きFKは設けず履歴側の型別FKから検索する。マイグレーションでは参照先表を先に作成するか後からFKを追加する。商品行を共通排他対象とする方針、店舗設定行との順序、複数商品CSVのロック順、数量・金額上限、操作結果の保持と履歴参照、発生元の複合FK、追記専用権限は第8〜14章で確定する。現時点のCHECK式は設計案であり、DDL実行検証は後続工程で行う。

### 7.8 販売実績・販売訂正関連テーブル

#### TBL-010：sales（販売実績）

対象：v0.1.0。関連要件：FR-026〜029、FR-033〜035。

| カラム名           | 論理名     | データ型    | NULL許容 | デフォルト | 制約・説明          |
| ------------------ | ---------- | ----------- | -------- | ---------- | ------------------- |
| id                 | 識別子     | BIGINT      | No       | IDENTITY   | PK                  |
| product_id         | 商品       | BIGINT      | No       | なし       | FK products.id      |
| sales_date         | 販売日     | DATE        | No       | なし       | 有限日付            |
| mode               | 登録区分   | VARCHAR(16) | No       | なし       | normal / historical |
| status             | 状態       | VARCHAR(16) | No       | valid      | valid / canceled    |
| original_quantity  | 元数量     | BIGINT      | No       | なし       | 非負                |
| original_amount    | 元売上金額 | BIGINT      | No       | なし       | 円、非負            |
| effective_quantity | 有効数量   | BIGINT      | No       | なし       | 非負                |
| effective_amount   | 有効金額   | BIGINT      | No       | なし       | 円、非負            |
| csv_import_id      | 登録元     | BIGINT      | No       | なし       | FK csv_imports.id   |
| csv_row_no         | CSV行番号  | INTEGER     | No       | なし       | 正整数              |
| created_by         | 登録者     | BIGINT      | No       | なし       | FK accounts.id      |
| created_at         | 登録日時   | TIMESTAMPTZ | No       | なし       | 有限時点            |
| updated_by         | 更新者     | BIGINT      | No       | なし       | FK accounts.id      |
| updated_at         | 更新日時   | TIMESTAMPTZ | No       | なし       | 有限時点            |
| version            | 更新版     | BIGINT      | No       | 1          | >=1                 |

**制約**

PK id、UNIQUE(product_id,sales_date)、UNIQUE(csv_import_id,csv_row_no)。各数量・金額は第8章の上限内、数量0なら対応金額0。取消済みなら有効数量・金額とも0。mode/statusは列挙値CHECK。

**更新・参照方針**

元数量・金額・商品・日付・区分・登録元は不変。初期登録時は有効値＝元値。初期化済み商品に限り、normalは取扱中かつ商品開始日以降、historicalは商品開始日前（停止商品も可）、いずれもJST当日以前。通常販売の非ゼロ数量のみ在庫減算。取消を含め一意性を維持。集計は有効値と元販売日を使用。

#### TBL-011：sale_corrections（販売訂正）

対象：v0.1.0。関連要件：FR-029。

| カラム名        | 論理名     | データ型     | NULL許容 | デフォルト | 制約・説明                 |
| --------------- | ---------- | ------------ | -------- | ---------- | -------------------------- |
| id              | 識別子     | BIGINT       | No       | IDENTITY   | PK                         |
| sale_id         | 元実績     | BIGINT       | No       | なし       | FK sales.id                |
| correction_no   | 訂正連番   | BIGINT       | No       | なし       | >=1                        |
| action          | 操作       | VARCHAR(16)  | No       | なし       | correct / cancel / restore |
| status_before   | 訂正前状態 | VARCHAR(16)  | No       | なし       | valid / canceled           |
| status_after    | 訂正後状態 | VARCHAR(16)  | No       | なし       | valid / canceled           |
| quantity_before | 前数量     | BIGINT       | No       | なし       | 非負                       |
| quantity_after  | 後数量     | BIGINT       | No       | なし       | 非負                       |
| amount_before   | 前金額     | BIGINT       | No       | なし       | 非負                       |
| amount_after    | 後金額     | BIGINT       | No       | なし       | 非負                       |
| reason          | 理由       | VARCHAR(500) | No       | なし       | 空白のみ不可               |
| business_date   | 訂正日     | DATE         | No       | なし       | JST当日                    |
| operation_id    | 操作記録   | BIGINT       | No       | なし       | FK operations.id           |
| created_by      | 登録者     | BIGINT       | No       | なし       | FK accounts.id             |
| created_at      | 登録日時   | TIMESTAMPTZ  | No       | なし       | 有限時点                   |

**制約**

UNIQUE(sale_id,correction_no)、UNIQUE(operation_id)。前後の数量・金額はsalesと同じ制約。correctはvalid→validかつ値変更あり、cancelはvalid→canceled、restoreはcanceled→valid。取消状態の数量・金額は0。

**更新・参照方針**

元実績をロックし直前の有効値と前値を一致させる。normalの在庫差分は前数量−後数量、historicalは0。差分0なら履歴なし。停止商品のnormal訂正は結果在庫0のみ。理由・前後値を追記しsalesの有効値とversionを更新。元日付は変更しない。誤商品・日付は取消後に別操作で正しい登録または既存実績の訂正・解除を行う。

### 7.9 CSVインポート関連テーブル

#### TBL-012：csv_previews（CSV検証プレビュー）

対象：v0.1.0。関連要件：FR-031、FR-032。

| カラム名            | 論理名           | データ型     | NULL許容 | デフォルト | 制約・説明                   |
| ------------------- | ---------------- | ------------ | -------- | ---------- | ---------------------------- |
| id                  | 識別子           | BIGINT       | No       | IDENTITY   | PK                           |
| preview_token       | 公開識別子       | UUID         | No       | なし       | UNIQUE                       |
| filename            | 表示用ファイル名 | VARCHAR(255) | No       | なし       | パス除去                     |
| mode                | 登録区分         | VARCHAR(16)  | No       | なし       | normal / historical          |
| status              | 検証状態         | VARCHAR(16)  | No       | なし       | valid / invalid              |
| row_count           | 解析行数         | INTEGER      | No       | なし       | 0〜5000                      |
| error_count         | エラー件数       | INTEGER      | No       | なし       | 非負                         |
| file_digest         | 内容指紋         | BYTEA        | No       | なし       | SHA-256、32バイト            |
| expires_at          | 有効期限         | TIMESTAMPTZ  | No       | なし       | created_atより後             |
| consumed_at         | 確定成功時点     | TIMESTAMPTZ  | Yes      | NULL       | 未消費はNULL                 |
| created_by          | 登録者           | BIGINT       | No       | なし       | FK accounts.id               |
| created_at          | 登録日時         | TIMESTAMPTZ  | No       | なし       | 有限時点                     |
| owner_session_id    | 所有セッション   | BIGINT       | No       | なし       | セッションIDの不変値、FKなし |
| product_snapshot    | 商品別確認値     | JSONB        | No       | {}         | 商品・在庫版、開始日、数量   |
| diagnostics         | 全体診断         | JSONB        | No       | []         | 安全なファイル・商品診断     |
| valid_count         | 正常行数         | INTEGER      | No       | 0          | 非負                         |
| invalid_count       | 異常行数         | INTEGER      | No       | 0          | 非負                         |
| inspection_complete | 検査完了         | BOOLEAN      | No       | false      | validならtrue                |

**制約**

UNIQUE(preview_token)、状態・区分CHECK、validならrow_count>0、error_count=0、inspection_complete=true、valid_count=row_count、invalid_count=0。

**更新・参照方針**

作成セッションのみ参照・確定可。期限は検証完了後30分。UTF-8、sales_date,product_code,quantity,sales_amount、5MiB・5000行を上限。解析不能・上限超過は行保存前に拒否可。原本は恒久保存しない。

#### TBL-013：csv_preview_rows（CSV検証行）

対象：v0.1.0。関連要件：FR-031、FR-032。

| カラム名         | 論理名         | データ型    | NULL許容 | デフォルト | 制約・説明                         |
| ---------------- | -------------- | ----------- | -------- | ---------- | ---------------------------------- |
| id               | 識別子         | BIGINT      | No       | IDENTITY   | PK                                 |
| preview_id       | プレビュー     | BIGINT      | No       | なし       | FK csv_previews.id、DELETE CASCADE |
| row_no           | データ行番号   | INTEGER     | No       | なし       | 1〜5000                            |
| product_code     | 入力商品コード | VARCHAR(50) | Yes      | NULL       | 解析成功時の正規化値               |
| product_id       | 解決商品       | BIGINT      | Yes      | NULL       | FK products.id                     |
| sales_date       | 販売日         | DATE        | Yes      | NULL       | 解析不能時NULL                     |
| quantity         | 数量           | BIGINT      | Yes      | NULL       | 解析不能時NULL                     |
| sales_amount     | 金額           | BIGINT      | Yes      | NULL       | 解析不能時NULL                     |
| errors           | 検証エラー     | JSONB       | No       | []         | 配列、コードと安全な説明           |
| source_record_no | 元レコード番号 | INTEGER     | No       | なし       | ヘッダー含む論理番号               |
| error_count      | 行診断総数     | INTEGER     | No       | 0          | 非負                               |

**制約**

UNIQUE(preview_id,row_no)、jsonb_typeof(errors)='array'。解析済み値は有限日付・非負・上限内。

**更新・参照方針**

不正な生入力を無制限に保持しない。validプレビューは全行の必須値・商品解決・エラーなしを保証。確定時は保存値を使用し、商品状態・開始日・重複・合計在庫を再検証。

#### TBL-014：csv_imports（CSV登録履歴）

対象：v0.1.0。関連要件：FR-033〜035。

| カラム名         | 論理名             | データ型      | NULL許容 | デフォルト | 制約・説明          |
| ---------------- | ------------------ | ------------- | -------- | ---------- | ------------------- |
| id               | 識別子             | BIGINT        | No       | IDENTITY   | PK                  |
| preview_token    | 元プレビュー識別子 | UUID          | No       | なし       | 一時表へのFKなし    |
| filename         | ファイル名         | VARCHAR(255)  | No       | なし       | 安全な表示名        |
| mode             | 登録区分           | VARCHAR(16)   | No       | なし       | normal / historical |
| status           | 処理結果           | VARCHAR(16)   | No       | なし       | success / failed    |
| planned_count    | 予定件数           | INTEGER       | No       | なし       | 0〜5000             |
| registered_count | 登録件数           | INTEGER       | No       | なし       | 0〜5000             |
| product_count    | 対象商品数         | INTEGER       | No       | なし       | 0〜5000             |
| sales_date_from  | 対象開始日         | DATE          | Yes      | NULL       | 不明時NULL          |
| sales_date_to    | 対象終了日         | DATE          | Yes      | NULL       | 不明時NULL          |
| quantity_total   | 登録数量合計       | NUMERIC(30,0) | No       | なし       | 非負                |
| amount_total     | 登録金額合計       | NUMERIC(30,0) | No       | なし       | 非負                |
| movement_count   | 変動件数           | INTEGER       | No       | なし       | 0〜5000             |
| failure_code     | 失敗理由コード     | VARCHAR(64)   | Yes      | NULL       | 成功時NULL          |
| failure_detail   | 安全な理由         | VARCHAR(500)  | Yes      | NULL       | 秘密・生CSVなし     |
| operation_id     | 操作記録           | BIGINT        | No       | なし       | FK operations.id    |
| created_by       | 登録者             | BIGINT        | No       | なし       | FK accounts.id      |
| created_at       | 登録日時           | TIMESTAMPTZ   | No       | なし       | 有限時点            |
| finished_at      | 確定日時           | TIMESTAMPTZ   | No       | なし       | 受理日時以降        |

**制約**

UNIQUE(operation_id)、成功したpreview_tokenのみ部分UNIQUE。successならregistered_count=planned_count>0、failure_code NULL。failedなら登録件数・登録合計・変動件数0、failure_code必須。日付は両方NULLまたは開始<=終了。

**更新・参照方針**

成功履歴とsales・在庫・操作結果を同一トランザクションで確定。失敗は業務ロールバック後に操作結果と別トランザクションで確定し、成功済みでないことを再確認。検証・確認取消は履歴対象外。登録時集計は後の訂正で変更しない。DB停止等で記録不能なら結果不明として復旧後照合する。

### 7.10 モデル管理関連テーブル

#### TBL-019：model_versions（モデル版）

対象：v1.0.0。関連要件：AR-003〜005、AR-007、NFR-048、NFR-051。

| カラム名        | 論理名       | データ型     | NULL許容 | デフォルト | 制約・説明                                 |
| --------------- | ------------ | ------------ | -------- | ---------- | ------------------------------------------ |
| id              | 識別子       | BIGINT       | No       | IDENTITY   | PK                                         |
| version_code    | モデル版識別 | VARCHAR(100) | No       | なし       | UNIQUE                                     |
| method          | 予測方式     | VARCHAR(64)  | No       | なし       | ベースライン含む                           |
| artifact_uri    | 成果物位置   | TEXT         | Yes      | NULL       | 成果物不要方式のみNULL                     |
| artifact_digest | 成果物指紋   | BYTEA        | Yes      | NULL       | SHA-256                                    |
| metadata        | 再現情報     | JSONB        | No       | なし       | データ版・コード・設定・特徴量・環境・指標 |
| created_at      | 登録日時     | TIMESTAMPTZ  | No       | なし       | 有限時点                                   |

**制約**

UNIQUE(version_code)、成果物位置と指紋は両方NULLまたは両方非NULL、指紋32バイト、metadataはobject。

**更新・参照方針**

版は不変。学習済み成果物の安全な読み込みと指紋検証を採用前に行う。評価指標の未定義値は理由付きNULL。秘密情報を含めない。

#### TBL-020：model_activations（モデル採用履歴）

対象：v1.0.0。関連要件：NFR-048、NFR-051。

| カラム名         | 論理名   | データ型     | NULL許容 | デフォルト | 制約・説明           |
| ---------------- | -------- | ------------ | -------- | ---------- | -------------------- |
| id               | 識別子   | BIGINT       | No       | IDENTITY   | PK                   |
| model_version_id | 採用版   | BIGINT       | No       | なし       | FK model_versions.id |
| activation_no    | 採用連番 | BIGINT       | No       | なし       | UNIQUE、正整数       |
| reason           | 採用理由 | VARCHAR(500) | No       | なし       | 空白のみ不可         |
| actor_label      | 運用主体 | VARCHAR(100) | No       | なし       | 運用者識別、秘密なし |
| created_at       | 採用日時 | TIMESTAMPTZ  | No       | なし       | 有限時点             |

**制約**

UNIQUE(activation_no)、activation_no>=1。

**更新・参照方針**

運用コマンドによる手動採用・切り戻しを追記。専用トランザクションロックで直列化し最大連番を現在採用とする。切り戻しも新規採用連番を発行し旧結果を再有効化しない。

### 7.11 需要予測関連テーブル

#### TBL-021：forecast_runs（予測実行）

対象：v1.0.0。関連要件：FR-044〜047、NFR-009、NFR-050。

| カラム名         | 論理名           | データ型    | NULL許容 | デフォルト | 制約・説明                                                    |
| ---------------- | ---------------- | ----------- | -------- | ---------- | ------------------------------------------------------------- |
| id               | 識別子           | BIGINT      | No       | IDENTITY   | PK                                                            |
| model_version_id | 採用版           | BIGINT      | No       | なし       | FK model_versions.id                                          |
| activation_id    | 採用履歴         | BIGINT      | No       | なし       | FK model_activations.id                                       |
| reference_date   | 基準日           | DATE        | No       | なし       | 受理時JST前日                                                 |
| status           | 実行状態         | VARCHAR(24) | No       | queued     | queued / running / completed / partial / unavailable / failed |
| started_at       | 開始日時         | TIMESTAMPTZ | Yes      | NULL       | 未開始NULL                                                    |
| finished_at      | 終了日時         | TIMESTAMPTZ | Yes      | NULL       | 未終了NULL                                                    |
| heartbeat_at     | 生存確認         | TIMESTAMPTZ | Yes      | NULL       | 実行中更新                                                    |
| error_code       | 実行エラー       | VARCHAR(64) | Yes      | NULL       | 安全なコード                                                  |
| operation_id     | 操作記録         | BIGINT      | No       | なし       | FK operations.id                                              |
| created_by       | 登録者           | BIGINT      | No       | なし       | FK accounts.id                                                |
| created_at       | 登録日時         | TIMESTAMPTZ | No       | なし       | 有限時点                                                      |
| claim_token      | 実行取得トークン | UUID        | Yes      | NULL       | 実行中必須、終端書込をフェンス                                |

**制約**

UNIQUE(operation_id)、状態CHECK、終了状態はfinished_at必須。採用履歴とモデル版一致をサービスで保証。

**更新・参照方針**

受理時に対象商品集合を固定し1件以上の商品別行と同時作成。空集合は受理しない。状態は商品別結果から集約し、全成功completed、成功と非成功混在partial、全予測不可unavailable、成功なしで失敗ありfailed。未処理を成功・予測不可に数えない。

#### TBL-022：forecast_product_results（商品別予測結果）

対象：v1.0.0。関連要件：FR-044〜047、NFR-049〜050。

| カラム名      | 論理名       | データ型    | NULL許容 | デフォルト | 制約・説明                               |
| ------------- | ------------ | ----------- | -------- | ---------- | ---------------------------------------- |
| id            | 識別子       | BIGINT      | No       | IDENTITY   | PK                                       |
| product_id    | 商品         | BIGINT      | No       | なし       | FK products.id                           |
| run_id        | 予測実行     | BIGINT      | No       | なし       | FK forecast_runs.id                      |
| status        | 商品状態     | VARCHAR(16) | No       | pending    | pending / success / unavailable / failed |
| input_digest  | 入力指紋     | BYTEA       | Yes      | NULL       | 成功時必須、32バイト                     |
| input_from    | 入力開始日   | DATE        | Yes      | NULL       | 成功時必須                               |
| input_to      | 入力終了日   | DATE        | Yes      | NULL       | 成功時必須                               |
| method        | 実使用方式   | VARCHAR(64) | Yes      | NULL       | 成功時必須                               |
| input_summary | 充足性情報   | JSONB       | No       | {}         | 件数・欠損・判定根拠                     |
| reason_code   | 理由         | VARCHAR(64) | Yes      | NULL       | 非成功の確定時必須                       |
| finished_at   | 商品処理終了 | TIMESTAMPTZ | Yes      | NULL       | 確定時必須                               |

**制約**

UNIQUE(run_id,product_id)、状態CHECK、successなら入力指紋・範囲・方式必須、非成功確定時理由必須。

**更新・参照方針**

入力は基準日までの有効販売とモデルが実際に使う特徴量・欠損区別を正規化しSHA-256で識別する。推論用スナップショットと指紋は同一読み取り時点から作成。保存時と参照時に再計算し入力変更を検出する。対象期間・正規化規則はモデル版に固定。業務利用は有効条件を満たす成功結果の生成日時降順、同時刻は結果ID降順。最新受理実行状態は別管理する。

#### TBL-023：forecast_daily_values（日別予測値）

対象：v1.0.0。関連要件：FR-044、FR-046〜048、NFR-049。

| カラム名          | 論理名     | データ型         | NULL許容 | デフォルト | 制約・説明                     |
| ----------------- | ---------- | ---------------- | -------- | ---------- | ------------------------------ |
| id                | 識別子     | BIGINT           | No       | IDENTITY   | PK                             |
| product_result_id | 商品別結果 | BIGINT           | No       | なし       | FK forecast_product_results.id |
| forecast_date     | 予測対象日 | DATE             | No       | なし       | 有限日付                       |
| quantity          | 予測需要   | DOUBLE PRECISION | No       | なし       | 有限非負                       |

**制約**

UNIQUE(product_result_id,forecast_date)、CHECK(quantity>=0 AND quantity<'Infinity'::double precision)。

**更新・参照方針**

成功結果と基準日翌日から連続14日分を同時確定。失敗・予測不可は日別行なし。確定後は不変。基準日がJST前日でない、入力変更、採用履歴不一致、停止商品、旧版等を有効性判定で区別し、無効結果を発注に使わない。優先表示順と複数無効理由の優先順位は2-Hで確定。

### 7.12 発注条件関連データ

#### TBL-016：product_order_settings（商品発注条件）

対象：v1.0.0。関連要件：FR-037、FR-052。

| カラム名       | 論理名       | データ型    | NULL許容 | デフォルト | 制約・説明         |
| -------------- | ------------ | ----------- | -------- | ---------- | ------------------ |
| product_id     | 商品         | BIGINT      | No       | なし       | PK、FK products.id |
| lead_time_days | リードタイム | INTEGER     | No       | なし       | 1〜7               |
| safety_stock   | 安全在庫     | BIGINT      | No       | なし       | 非負               |
| created_by     | 登録者       | BIGINT      | No       | なし       | FK accounts.id     |
| created_at     | 登録日時     | TIMESTAMPTZ | No       | なし       | 有限時点           |
| updated_by     | 更新者       | BIGINT      | No       | なし       | FK accounts.id     |
| updated_at     | 更新日時     | TIMESTAMPTZ | No       | なし       | 有限時点           |
| version        | 更新版       | BIGINT      | No       | 1          | >=1                |

**制約**

PK product_id、CHECK(lead_time_days BETWEEN 1 AND 7)、安全在庫は第8章の数量範囲。

**更新・参照方針**

未設定は行なし。見直し間隔は全商品共通1日なので列を設けない。取扱中のみ登録・更新。現在庫、既存予定、予測値を変更しない。

### 7.13 欠品リスク・発注提案関連データ

欠品リスク・将来在庫・発注提案は独立テーブルを設けず、同一読み取りスナップショットから動的算出する。根拠には算出日時、基準日、予測結果ID、現在庫、当日有効販売、発注条件、対象入荷予定と有効未入荷数量、計算方式版を含める。過去に返した結果を更新する処理は設けない。過去提案の永続閲覧・監査は必須機能ではないとの設計判断であり、FR-TBD-036を2-Hで確認する。必要なら新規テーブルIDを追加し、既存IDを再利用しない。

当日残需要=max(0,当日予測−当日有効販売)、以降は日別予測を使用。現在庫に既入荷分を再加算せず、有効未入荷分のみ予定日に加算。遅延予定は再確認まで除外。現在庫0または有効な将来在庫<=0なら欠品リスク、十分な情報があり安全在庫未満なら安全在庫リスク。情報不足はリスクなしと区別する。発注対象期間はリードタイム＋見直し間隔、基本数量と日別補正数量の大きい方を採用する要件に従う。詳細式・数値誤差・根拠の保持要否は2-Hで検証する。

### 7.14 入荷予定関連テーブル

#### TBL-017：incoming_schedules（入荷予定）

対象：v1.0.0。関連要件：FR-038、FR-056〜060。

| カラム名                 | 論理名       | データ型     | NULL許容 | デフォルト | 制約・説明       |
| ------------------------ | ------------ | ------------ | -------- | ---------- | ---------------- |
| id                       | 識別子       | BIGINT       | No       | IDENTITY   | PK               |
| product_id               | 商品         | BIGINT       | No       | なし       | FK products.id   |
| order_date               | 発注日       | DATE         | No       | なし       | 有限日付         |
| scheduled_date           | 入荷予定日   | DATE         | No       | なし       | 発注日以降       |
| scheduled_quantity       | 予定数量     | BIGINT       | No       | なし       | 正整数           |
| canceled_quantity        | 取消数量     | BIGINT       | No       | 0          | 非負             |
| canceled_at              | 取消日時     | TIMESTAMPTZ  | Yes      | NULL       | 未取消NULL       |
| canceled_by              | 取消者       | BIGINT       | Yes      | NULL       | FK accounts.id   |
| note                     | 備考         | VARCHAR(500) | Yes      | NULL       | 任意             |
| operation_id             | 操作記録     | BIGINT       | No       | なし       | FK operations.id |
| created_by               | 登録者       | BIGINT       | No       | なし       | FK accounts.id   |
| created_at               | 登録日時     | TIMESTAMPTZ  | No       | なし       | 有限時点         |
| updated_by               | 更新者       | BIGINT       | No       | なし       | FK accounts.id   |
| updated_at               | 更新日時     | TIMESTAMPTZ  | No       | なし       | 有限時点         |
| version                  | 更新版       | BIGINT       | No       | 1          | >=1              |
| external_order_reference | 外部発注参照 | VARCHAR(100) | Yes      | NULL       | 任意、非一意     |

**制約**

UNIQUE(operation_id)、UNIQUE(id,product_id)、予定数量>0、0<=取消数量<=予定数量。取消日時・取消者は同時NULLまたは同時非NULL、未取消は取消数量0、取消済みは取消数量>0。

**更新・参照方針**

有効入荷数量は関連receipts.effective_quantityの合計から導出。未取消は未入荷=予定−有効入荷、取消済みは未入荷0かつ予定=有効入荷+取消数量。未入荷>0かつ予定日<JST当日なら遅延。状態は取消済み、入荷完了、一部入荷済み、入荷予定を導出し遅延は別フラグ。予定変更は受入済み数量を下回らず、完了・取消済みは通常変更不可。日付変更時のみ新日付の制約を再検証。入荷訂正で完了から再開可能、取消済みへの訂正は通常禁止。receipts(incoming_schedule_id,product_id)に複合FKを追加。

#### TBL-018：incoming_schedule_changes（入荷予定変更履歴）

対象：v1.0.0。関連要件：FR-058〜060。

| カラム名      | 論理名   | データ型     | NULL許容 | デフォルト | 制約・説明                   |
| ------------- | -------- | ------------ | -------- | ---------- | ---------------------------- |
| id            | 識別子   | BIGINT       | No       | IDENTITY   | PK                           |
| schedule_id   | 予定     | BIGINT       | No       | なし       | FK incoming_schedules.id     |
| change_no     | 変更連番 | BIGINT       | No       | なし       | 正整数                       |
| action        | 操作     | VARCHAR(16)  | No       | なし       | edit / cancel                |
| before_values | 変更前   | JSONB        | No       | なし       | 予定日・数量・備考・取消情報 |
| after_values  | 変更後   | JSONB        | No       | なし       | 同一スキーマ                 |
| reason        | 理由     | VARCHAR(500) | Yes      | NULL       | 取消理由は必須               |
| operation_id  | 操作記録 | BIGINT       | No       | なし       | FK operations.id             |
| created_by    | 登録者   | BIGINT       | No       | なし       | FK accounts.id               |
| created_at    | 登録日時 | TIMESTAMPTZ  | No       | なし       | 有限時点                     |

**制約**

UNIQUE(schedule_id,change_no)、UNIQUE(operation_id)、action CHECK、JSONB object、変更・取消とも理由必須。

**更新・参照方針**

予定行をロックし前後値を追記。変更・取消は在庫を変更しない。入荷・訂正による状態変化は実績履歴から追跡し、手動変更履歴と混同しない。

### 7.15 共通データ管理関連テーブル

#### TBL-015：operations（操作結果）

対象：v0.1.0。関連要件：CFR-003、CFR-004、BRL-044。

| カラム名         | 論理名         | データ型    | NULL許容 | デフォルト | 制約・説明                 |
| ---------------- | -------------- | ----------- | -------- | ---------- | -------------------------- |
| id               | 識別子         | BIGINT      | No       | IDENTITY   | PK                         |
| account_id       | 操作主体       | BIGINT      | No       | なし       | FK accounts.id             |
| request_key      | 操作UUID       | UUID        | No       | なし       | クライアント生成           |
| operation_type   | 操作種別       | VARCHAR(64) | No       | なし       | 許可リスト                 |
| request_digest   | 内容指紋       | BYTEA       | No       | なし       | SHA-256、32バイト          |
| status           | 状態           | VARCHAR(16) | No       | pending    | pending / success / failed |
| result_data      | 確定結果       | JSONB       | Yes      | NULL       | 安全な最小応答             |
| created_at       | 受理日時       | TIMESTAMPTZ | No       | なし       | 有限時点                   |
| finished_at      | 確定日時       | TIMESTAMPTZ | Yes      | NULL       | 確定時必須                 |
| owner_session_id | 所有セッション | BIGINT      | No       | なし       | 不変ID、FKなし             |

**制約**

UNIQUE(account_id,request_key)（別セッションからの再送・照会は404）、状態CHECK、確定状態はfinished_atとresult_data必須。

**更新・参照方針**

操作種別・対象・正規化済み内容・期待versionを指紋に含める。認証・主体・内容照合後、確定済み同一要求は保存結果を返す。異なる内容は拒否。通常操作は予約と業務更新を同一トランザクションで行い、失敗時ロールバック。CSV確定の失敗履歴は別トランザクションで確定するため同一キーの直列化を第12章で保証。予測受理の成功は実行完了と区別する。業務履歴から参照される操作行は削除しない。

**Phase 2-Jで確定した設計契約**

FIX-009/024/025：validは検査完了・異常0・正常行数=row_count。診断詳細は全体100件、総数は別保持。

## 8. データ整合性・制約設計

### 8.1 制約設計方針

行内の不変条件はDB、時点・複数行の条件はサービスとロックで保証する。CHECKのUNKNOWN通過を防ぐため必須列はNOT NULL、条件付き必須はIS NOT NULLを明記する。

### 8.2 主キー制約

全23表のPKは第7章の定義に従う。inventoriesとproduct_order_settingsは共有PK、store_settingsは固定1、その他はIDENTITY。採番欠番を許容する。

### 8.3 外部キー制約

第7章のFKを全て設定する。入荷予定と実績の商品一致は複合FKで保証する。履歴発生元の商品一致はサービスで検証する。FK列の型を一致させる。

### 8.4 一意制約

商品コード、カテゴリ名、メール、商品・販売日、商品・変動連番、実績・訂正連番、予測実行・商品、商品別結果・予測日、操作主体・UUIDを一意にする。取消や停止を除外しない。CSV成功プレビューのみ部分一意。

### 8.5 NOT NULL制約

第7章のNo列をNOT NULLとする。未初期化は行なし、未設定はNULLまたは行なし、0は有効値。条件付き必須をCHECKで補う。

### 8.6 CHECK制約

新規設計判断として個別の実績数量・現在庫・予定数量・安全在庫を0〜999999999、登録売上金額を0〜999999999999999円とする（正数必須の列は下限1）。符号付き差分は絶対値999999999以下。既存第7章の非負制約に上限を追加する。集計はNUMERICで計算しAPIで安全整数超過は十進文字列とする。業務上限は2-Dで入力仕様と整合確認する。日付・日時は有限、予測は有限非負、状態・価格・理由は個別定義に従う。

### 8.7 参照先の削除および更新時の方針

業務表はRESTRICT。プレビュー行のみ親削除CASCADE。セッション期限切れ削除は業務履歴に影響しない。通常運用ロールは追記専用表のUPDATE/DELETEを付与しない方針。移行ロールは分離する。

### 8.8 テーブル間の整合性

現在庫と最終履歴の数量・連番、訂正前後の連続性、販売とCSV成功履歴、予定と有効入荷合計、成功予測と14日値をトランザクションで一致させる。定期的な読み取り整合性検査を運用手順に含める。

### 8.9 アプリケーション側で保証する業務ルール

JST当日、開始日境界、停止条件、設定完了、予測有効性、操作主体・期限・版、状態遷移はサービスで検証する。直接SQLによる業務更新は禁止する。

## 9. インデックス設計

### 9.1 インデックス設計方針

B-treeを基本としPK/UNIQUE索引を重複作成しない。FKの参照元は削除・結合・検索の必要性を確認する。

### 9.2 主要検索条件

商品コード・名称、カテゴリ、状態、業務日、記録日、販売区分、予定日、予測基準日・実行状態を主要条件とする。AND条件と安定順を使用する。

### 9.3 インデックス一覧

下表を初期索引候補とする。実測で採否を確定する。

| 表                       | 索引候補（列順）                                          | 用途     |
| ------------------------ | --------------------------------------------------------- | -------- |
| sessions                 | account_id, revoked_at                                    | 失効     |
| products                 | category_id, status, id                                   | 絞り込み |
| inventory_movements      | created_at, id / product_id, business_date, id            | 履歴     |
| receipts                 | product_id, receipt_date, id / incoming_schedule_id（v1） | 入荷     |
| sales                    | sales_date, product_id / status, sales_date               | 集計     |
| csv_previews             | expires_at                                                | 清掃     |
| csv_imports              | created_at, id                                            | 履歴     |
| incoming_schedules       | product_id, scheduled_date, id                            | 予定     |
| forecast_runs            | reference_date, id / status, heartbeat_at                 | 実行     |
| forecast_product_results | product_id, run_id                                        | 最新結果 |

訂正連番・日別値・操作UUIDは既存UNIQUE索引を利用する。その他FKの索引は実行計画に基づき追加する。

### 9.4 複合インデックスの設計

等価条件を先頭、範囲・順序を後方に置く。全件取得を避ける。部分一致検索は初期500商品で測定し必要時pg_trgmを検討する。照合順序は検索要件と整合させる。

### 9.5 集計処理に対する設計方針

有効販売を元販売日で集計する。現在カテゴリによる分類、現在仕入単価による概算評価を使用。集計専用表は初期導入しない。

### 9.6 性能検証および見直し方針

NFR-005〜010の規模・同時数でEXPLAIN (ANALYZE, BUFFERS)をテスト環境で実施。API p95、CSV各30秒、予測120秒を検証し索引追加の書込負荷も測る。

## 10. 履歴管理設計

### 10.1 履歴管理方針

元事実は不変、訂正・取消は追記、有効値は同一トランザクションで更新する。履歴は通常操作で削除しない。

### 10.2 在庫変動履歴

商品別連番で処理順を保持。業務日と記録時点を分離し過去日付登録で既存履歴を再構築しない。

### 10.3 入荷実績および訂正履歴

元入荷日・数量・単価を保存し訂正連番と前後数量を追記する。訂正理由は訂正表を正本とする。

### 10.4 販売実績および訂正・取消履歴

元販売と有効値、状態、訂正操作前後を保持。取消済みも一意制約対象。金額のみ訂正は変動履歴なし。

### 10.5 CSVインポート履歴

確定成功・失敗の履歴を保持。登録時集計は訂正で変えない。検証のみは確定履歴に含めない。

### 10.6 入荷予定の変更および取消履歴

手動変更・取消の前後値を追記。入荷実績訂正による状態変化は関連実績から追跡する。

### 10.7 需要予測およびモデル履歴

モデル版・採用履歴・予測実行・商品結果・日別値を保持。採用連番により切り戻し後の旧結果復活を防ぐ。

### 10.8 元データと有効値の管理

有効値は元事実と最終訂正の一致を検証可能にする。集計は有効値を使い、登録時集計は別概念とする。

## 11. トランザクション設計

### 11.1 トランザクション管理方針

CMP-002のAPI境界からアプリケーションサービスがトランザクションを所有し、リポジトリは独立commitしない。

### 11.2 トランザクション境界

1業務操作を1原子的更新単位とする。操作結果も同時確定。CSV全行は単一単位、推論は商品単位の結果確定と実行状態集約に分離する。

### 11.3 初期在庫登録

店舗設定・商品をロックし開始日と未初期化を検証、現在庫と初期履歴を作成。数量0でも履歴1件。

### 11.4 入荷実績登録・訂正

商品・在庫・関連予定・実績を順序通りロック。登録は正数量加算、訂正は新有効値−旧有効値。予定残数・停止条件・非負を検証し実績・訂正・在庫・履歴を同時確定。

### 11.5 在庫調整

商品と在庫をロック、期待版・理由・方向・非負を確認、連番と現在庫を更新し履歴追加。

### 11.6 販売実績登録・訂正・取消・取消解除

商品・在庫・販売をロック。通常販売は数量減算、訂正は旧−新。過去販売は在庫不変。取消・解除は状態と有効値を一体更新する。

### 11.7 CSVインポート

操作キーとプレビューを排他し所有者・期限・未消費を確認。店舗設定と対象商品を昇順ロック、全行再検証し成功履歴・販売・在庫・変動履歴・消費時点を同時確定。失敗時は全件ロールバックし失敗履歴を別単位で記録する。

### 11.8 入荷予定登録・変更・取消

商品と予定をロック、関連実績合計を取得し変更・取消可否を判定。変更履歴と予定を同時確定。現在庫を変更しない。

### 11.9 需要予測実行および結果保存

受理時に採用版と対象を固定。推論中はDB更新ロックを保持しない。入力読み取りは一貫したスナップショット。商品結果保存時に入力を再検証し、成功14行を一括保存。実行終了時に件数・状態を集約。異常終了は未処理を失敗として理由付き確定する。

### 11.10 ロールバック方針

例外時は全業務更新をrollback。結果不明は操作UUIDで照会し、成功を確認せず別キーで再送しない。DB停止時は失敗履歴の即時保存を保証できない。

**Phase 2-Jで確定した設計契約**

FIX-007/008：商品ロック下で予定集合を再検証し、連携入荷・訂正で予定versionを加算。

## 12. 同時実行制御・冪等性設計

### 12.1 同時実行制御方針

楽観的versionと行ロックを併用。未存在行の競合は親行ロックと一意制約で防止する。

### 12.2 トランザクション分離レベル

更新はREAD COMMITTED＋明示ロックを基本。複数読取の分析・発注計算・予測入力取得は短いREPEATABLE READ読取トランザクションで統一する。長時間推論は外部で実行。

### 12.3 ロック方針

共通順序は操作キー排他→プレビュー（該当時）→店舗設定（初期化・CSV・開始日変更）→商品ID昇順→現在庫→入荷予定ID昇順→入荷実績・販売実績ID昇順→履歴追加。商品停止・予定・販売・初期化は同じ商品親ロックを必ず取得。設定完了判定と商品新規・停止・初期化は店舗設定ロックで直列化する。店舗設定未存在時は固定のトランザクションadvisory lockを使用し設定行の有無にかかわらず同じ鍵を取得する。モデル採用・予測受理は専用鍵で直列化し業務更新鍵と逆順取得しない。

### 12.4 更新競合の検出

期待versionをロック後に照合し不一致は拒否。確認画面の在庫・実績・予定等の依存版も必要に応じ照合する。版の具体的なAPI表現は2-D。

### 12.5 重複登録の防止

一意制約を最終防壁とする。別キーの同一内容入荷は別実績として許容する。販売は商品日一意、CSVは成功プレビュー一意。

### 12.6 操作識別情報の管理

UUIDは主体単位で一意。操作キーに対応するセッションレベルadvisory lockを専用DB接続で取得し、CSV失敗記録まで保持する。接続をプールへ返す前にfinallyで解放、切断時はDBが解放。ハッシュ衝突は余分な直列化のみとし、真正性はUUIDと指紋で確認する。接続方式の適合性はPhase 3で検証する。

### 12.7 再試行および処理結果不明時の方針

認証と内容照合後、確定済み同一キーの結果を期限・最新版検査より先に返す。異なる内容は拒否。未確定は再照会または同一キー再試行。失敗確定後の修正操作は新キーを使用する。

### 12.8 デッドロックへの対応方針

デッドロック・serialization failureは全体rollback後、同一キーで最大2回の短いジッター付き再試行を候補とする。業務競合は自動再試行しない。タイムアウトは2-D・2-Iで調整。

### 12.9 長時間処理との責務分離

CSV解析・推論は更新ロック外。予測のheartbeatと期限監視で孤立実行を失敗確定し、遅延ワーカーは状態確認後に保存を拒否する。ジョブ実行方式は2-H・2-Iで決定。

**Phase 2-Jで確定した設計契約**

FIX-005：operations.result_dataはhttp_statusと安全なbodyを保持。

FIX-020：CSVプレビュー・操作結果照会は認証済みの作成セッションID一致を必須とし、不一致は404。操作キーの一意性はアカウント単位を維持し、別セッションから同一キーで再実行しない。セッション失効後は参照・再送不可。セッションIDは再利用せず、履歴側はFKなしの不変識別子として保持する。再ログイン後に結果不明なら共有業務履歴を確認し、新キーで盲目的に再実行しない。

## 13. データライフサイクル管理

### 13.1 データ保持方針

業務履歴と参照先は通常運用中保持し、削除期限を初期導入しない。容量を監視する。

### 13.2 業務データおよび履歴の保持

商品・実績・訂正・予定・操作結果を保持。参照される操作行は削除しない。公開デモ全体リセットは別運用。

### 13.3 一時データの保持および削除

プレビューは暫定30分で失効、期限後24時間以内の定期削除を候補とする。失効セッションは30日以内削除を候補とし2-Eで確定。確定履歴と操作結果は一時表に依存しない。

### 13.4 予測結果およびモデル情報の保持

予測結果とモデル版・採用履歴を保持。使用中・参照中成果物を削除しない。容量に応じアーカイブを検討し旧結果を有効化しない。

### 13.5 バックアップ・リストアとの関係

DBバックアップとモデル成果物の対応版を記録。隔離環境で復元検証し、RPO/RTO24時間はShould目標。具体的方式は2-I。

### 13.6 開発・テスト・公開デモ環境のデータ分離

開発・テスト・公開デモはDB・資格情報を分離。デモは架空データのみ、リセットは専用運用ロールで実施する。

**Phase 2-Jで確定した設計契約**

FIX-016：予測履歴30日候補、有効・実行中・参照必要行は保護。

## 14. マイグレーション・初期データ管理方針

### 14.1 マイグレーション管理方針

Alembicをスキーマ変更の正本とする。自動生成差分は手動レビューしSQLModel定義と一致させる。

### 14.2 スキーマ変更方針

追加→データ補完→制約追加を基本とする。破壊的変更はバックアップと復元手順を先に確認する。

### 14.3 初期データ管理方針

事前作成アカウントは安全な運用コマンドで登録。平文資格情報をseedやGitに置かない。店舗開始日は利用者が設定する。

### 14.4 データ移行方針

CSV販売登録は業務ルールに従う。移行用データは別途検証し、元データ件数・金額・在庫整合性を照合する。

### 14.5 リリース間の互換性

v1は8表と必要な列・FKを追加。既存入荷の予定参照はNULL。既存商品発注条件は未設定。旧版データの意味を変更しない。

### 14.6 マイグレーションの検証方針

空DBからhead、v0.1からv1、復元後のupgradeを実DBで試験。downgradeでデータ消失する場合は復元手順を採用する。

## 15. リリースごとの対象範囲

### 15.1 リリース区分の方針

第6章の15＋8表を基準とし未導入表へのFKを先行作成しない。

### 15.2 v0.1.0の対象範囲

TBL-001〜015、認証・設定・商品・在庫・販売・CSV・基本集計。ML依存なし。

### 15.3 v1.0.0の追加・拡張範囲

TBL-016〜023、入荷予定連携、予測・発注支援を追加。既存データの保持と互換性を検証する。

### 15.4 将来拡張の方針

多店舗、RBAC、外部POS、自動発注、専用監査基盤は将来範囲。現時点で不要なテーブルを追加しない。

## 16. 関連要件および設計との対応関係

### 16.1 対応関係の整理方針

以下は設計責務の対応であり実装・テスト合格を意味しない。詳細RTMは2-Jで更新する。

### 16.2 業務要件・業務ルールとの対応

BR-001〜005は商品・在庫・販売・CSV、BR-006〜010は予測・発注・分析、BR-011は入荷予定。BRL-001〜091の具体条件は第7〜12章と要件原文を照合する。

### 16.3 業務フローとの対応

BF-001〜002は業務全体、BF-003〜008は初期・商品・販売・入荷・調整、BF-009〜011は予測・発注・予定、BF-012〜013は集計・評価、BF-014〜015は訂正。第11章を処理設計の入力とする。

### 16.4 機能要件との対応

下表はFRの主なDB参照・責務を示す。画面やAPIのみの処理は独立テーブルを要求しない。

| 機能ID | 主な参照先                                        |
| ------ | ------------------------------------------------- |
| FR-001 | TBL-001〜002                                      |
| FR-002 | TBL-001〜002                                      |
| FR-003 | TBL-001〜002                                      |
| FR-004 | TBL-001〜002                                      |
| FR-005 | TBL-003〜006                                      |
| FR-006 | TBL-003〜006                                      |
| FR-007 | TBL-004                                           |
| FR-008 | TBL-004                                           |
| FR-009 | TBL-004                                           |
| FR-010 | TBL-004〜006、017（v1停止判定）                   |
| FR-011 | TBL-004〜006、017（v1停止判定）                   |
| FR-012 | TBL-004〜006、017（v1停止判定）                   |
| FR-013 | TBL-004〜006、017（v1停止判定）                   |
| FR-014 | TBL-004〜006、017（v1停止判定）                   |
| FR-015 | TBL-004〜006、017（v1停止判定）                   |
| FR-016 | TBL-005〜007、015                                 |
| FR-017 | TBL-005〜007、015                                 |
| FR-018 | TBL-005〜007、015                                 |
| FR-019 | TBL-006〜009、015、017（v1）                      |
| FR-020 | TBL-006〜009、015、017（v1）                      |
| FR-021 | TBL-006〜009、015、017（v1）                      |
| FR-022 | TBL-005〜007                                      |
| FR-023 | TBL-005〜007                                      |
| FR-024 | TBL-005〜007                                      |
| FR-025 | TBL-005〜007                                      |
| FR-026 | TBL-010〜011、006〜007、014〜015                  |
| FR-027 | TBL-010〜011、006〜007、014〜015                  |
| FR-028 | TBL-010〜011、006〜007、014〜015                  |
| FR-029 | TBL-010〜011、006〜007、014〜015                  |
| FR-030 | CSV形式（独立表なし）                             |
| FR-031 | TBL-012〜015、010、006〜007                       |
| FR-032 | TBL-012〜015、010、006〜007                       |
| FR-033 | TBL-012〜015、010、006〜007                       |
| FR-034 | TBL-012〜015、010、006〜007                       |
| FR-035 | TBL-012〜015、010、006〜007                       |
| FR-036 | TBL-004〜006、010                                 |
| FR-037 | TBL-016                                           |
| FR-038 | TBL-008〜009、017                                 |
| FR-039 | TBL-004〜005、010                                 |
| FR-040 | TBL-004〜005、010                                 |
| FR-041 | TBL-004〜005、010                                 |
| FR-042 | TBL-004〜005、010                                 |
| FR-043 | TBL-004〜005、010                                 |
| FR-044 | TBL-019〜023、010                                 |
| FR-045 | TBL-019〜023、010                                 |
| FR-046 | TBL-019〜023、010                                 |
| FR-047 | TBL-019〜023、010                                 |
| FR-048 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-049 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-050 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-051 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-052 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-053 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-054 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-055 | TBL-005〜006、010、016〜017、022〜023（動的算出） |
| FR-056 | TBL-017〜018、008〜009、015                       |
| FR-057 | TBL-017〜018、008〜009、015                       |
| FR-058 | TBL-017〜018、008〜009、015                       |
| FR-059 | TBL-017〜018、008〜009、015                       |
| FR-060 | TBL-017〜018、008〜009、015                       |

### 16.5 共通機能要件との対応

CFR-001〜008は入力制約、原子性、操作UUID、競合制御、エラー、日時数量金額、索引・ページング、NULLと状態の区別に対応する。

### 16.6 非機能要件との対応

NFR-001〜004は整合性・復旧、005〜010は性能、011〜018は運用・移行、019〜028は認証・保護、029〜037は環境・UI（DB直接責務外を含む）、038〜044は試験・品質、045〜051はML品質。第8〜14章を参照。

### 16.7 分析・評価成果物要件との対応

AR-001〜007、KPI-001〜004の評価はオフライン成果物を正本とし、モデル版に再現情報を保持する。評価値を実運用成果と混同しない。

### 16.8 システム基本設計との対応

CMP-003〜014が業務責務、CMP-015が永続化、CMP-016〜017が推論・学習、CMP-018が共通基盤。CMP-001〜002はUI/API。DF-001〜009の処理境界を第11章へ反映する。

### 16.9 画面設計との対応

SCR-001〜033の入力・表示に必要なデータを第7章で保持または導出する。画面と表を一対一にしない。詳細対応は2-Jで確認する。

### 16.10 要件トレーサビリティマトリクスとの関係

既存RTMは変更しない。2-Jで要件・設計・試験の対応、未決事項の状態、差分を更新する。

## 17. 未決事項および後続工程への引き継ぎ

### 17.1 未決事項の管理方針

未決事項はDB-TBD-001から採番し、確定方針と検証待ちを区別する。

### 17.2 データベース設計の未決事項

下表を後続工程の引き継ぎとする。

| ID         | 内容                               | 確認工程      |
| ---------- | ---------------------------------- | ------------- |
| DB-TBD-001 | 認証方式・セッション・メール正規化 | 2-E           |
| DB-TBD-002 | 数量上限・十進文字列API・競合版    | 2-D           |
| DB-TBD-003 | CSV期限・エラー保持・失敗記録      | 2-G           |
| DB-TBD-004 | ロック順・接続方式・再試行         | 2-F / Phase 3 |
| DB-TBD-005 | 入力指紋・代替方式・有効性         | 2-H / Phase 6 |
| DB-TBD-006 | 発注根拠の永続化要否               | 2-H           |
| DB-TBD-007 | 取消済み予定に紐づく入荷訂正例外   | 2-F / 2-H     |
| DB-TBD-008 | モデル成果物・ジョブ復旧           | 2-H / 2-I     |
| DB-TBD-009 | 保持期限・バックアップ・権限       | 2-E / 2-I     |
| DB-TBD-010 | 索引・制約・性能実測               | Phase 4 / 8   |

### 17.3 既存ドキュメントの未決事項との関係

FR-TBD-007〜020、029〜031、034〜038、048〜051とNFR-TBDの関連項目を2-Jで照合する。CSV上限はNFR-008を採用しFR-030の暫定値との差分を記録する。

### 17.4 後続の基本設計への引き継ぎ

2-Dは型・エラー・操作UUID、2-Eは認証・権限、2-Fはロックと状態遷移、2-GはCSV、2-Hは予測・発注、2-Iは復旧と運用を具体化する。

### 17.5 開発環境構築への引き継ぎ

Phase 3でPostgreSQL版・SQLModel/Alembic版・接続プール・advisory lock適合性を確認する。

### 17.6 バックエンド実装への引き継ぎ

Phase 4でDDL、リポジトリ、原子的ユースケース、競合・再試行を実装する。

### 17.7 機械学習関連工程への引き継ぎ

Phase 6〜7でモデル・入力指紋・14日出力・有効性・計算精度を検証する。

### 17.8 テスト工程への引き継ぎ

Phase 8で制約、境界値、同時実行、CSV全件rollback、モデル切り戻し、復元・性能を実DBで確認する。

## 18. 完了条件

- [x] 全23テーブルの基本定義とリリース区分を記載。
- [x] 制約・索引・履歴・トランザクション・競合・移行方針を記載。
- [x] FR-001〜060の主な対応先と未決事項を記載。
- [ ] 利用者による最終レビュー・Mermaid表示確認・PR承認。
- [ ] 実DBでのDDL・並行処理・性能検証（後続工程）。

本書v1.0は基本設計成果物のレビュー候補であり、実装検証完了を意味しない。

## 19. 改訂履歴

| バージョン | 更新日     | 更新内容                                                           |
| ---------- | ---------- | ------------------------------------------------------------------ |
| 0.1        | 2026-11-30 | ドキュメントの基本構成を作成                                       |
| 1.0        | 2026-11-30 | 全テーブル・共通処理設計・対応関係・未決事項を記載（レビュー候補） |
| 1.1        | 2026-12-01 | Phase 2-J 整合化・本文統合（検証待ち）                             |
