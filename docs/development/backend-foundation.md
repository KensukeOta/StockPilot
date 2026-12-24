# StockPilot バックエンド共通基盤

Phase 4-B / v0.1.0。業務仕様の正本は `docs/design/` と要件定義書。

## DBモデル・マイグレーション

- `app.infrastructure.models.metadata` をSQLModelとAlembicで共有する。
  業務モデル追加時はメタデータ設定を先に読み込み、Alembicのenv.pyで
  対象モデルを明示的にimportする。モデル未登録のまま自動生成しない。
- PK/FK/UNIQUE/indexの命名規約を設定する。正式な制約名はDB設計書を
  優先し、複合制約・CHECKは明示名を付ける。63バイト以内で一意にする。
- 代理PKは `BigInteger` + `Identity(always=True)`、共有PKはIDENTITYなし。
  UUID、DATE、TIMESTAMP(timezone=True)、整数、VARCHAR + CHECKを
  各表の定義に従って指定する。業務モデル・制約は導入工程で実装する。
- 0001_foundationは変更しない。新規表は新規リビジョンで導入する。
  autogenerateは補助であり、DDL、制約、権限、upgrade/downgradeをレビューする。
- Phase 4-Cの認証DDL導入に伴い、`database_ready` の期待リビジョンを
  `0002_auth` に更新した。Phase 4-Dでは `0003_setup_operations` に更新する。
  旧版・新版・複数headはreadyとしない。
- アプリロールの権限と既存のマイグレーション用ロックを維持する。

### DDL導入順（計画）

| 工程 | 新規表 |
| --- | --- |
| 4-C | accounts, sessions |
| 4-D | store_settings, operations |
| 4-E | categories |
| 4-F | products, inventories |
| 4-G | receipts, receipt_corrections, csv_imports, sales, sale_corrections, inventory_movements |
| 4-J | csv_previews, csv_preview_rows |

4-H/I/Kは上記の表を利用する。各工程で外部キーの依存を再確認し、
未導入のv1用表を参照しない。機能の完成順とDDL導入順は異なる。

## トランザクション

`transaction(engine)` は更新用READ COMMITTED。サービスが境界を所有し、
repositoryは独立commitしない。`read_transaction(engine)` は複数の読取を
同一の短いREPEATABLE READ・READ ONLYトランザクションで実行する。
一覧と件数などは同じセッションで取得する。読取専用セッションを更新や
認証の活動時刻更新に使わない。セッション内でDTOに変換して返す。

## API共通処理

- `app.api.types.InputModel` は未知フィールド拒否と厳密型検証。
  Identifier/Versionは正のBIGINT十進文字列（先頭ゼロなし）。Quantity、
  PositiveQuantity、UnitPrice、Amountは設計範囲内の厳密な整数。
  AggregateIntegerは符号付き十進文字列。集計ごとの符号制約は個別契約で扱う。
- BusinessDateは入力用のYYYY-MM-DD検証。出力はdateをJSON化する。
  UtcDatetimeは内部のtimezone-aware datetimeをUTCに正規化する出力用型。
- Paginationはクエリ用。page=1、page_size=20、最大100、offsetのBIGINT
  上限を検証する。Pageのtotalは整数。業務一覧では安定ソート・同一snapshotを使う。
- `app.core.time` はJST業務日とUTCの半開区間を扱う。期間上限や未来日禁止は
  個別業務で検証する。極端な日付は個別契約で制限する。
- `ApiError` は固定公開コードとメッセージを使用する。予期しない例外は
  INTERNAL_ERROR。構文不正JSONは400、入力制約違反は422。
  未知のHTTP例外は500に正規化し、405はMETHOD_NOT_ALLOWEDを追加採用する。
  422の汎用FieldErrorはfield/row_noをnullとし、入力値・例外・任意キーを返さない。
  具体的な項目名・行番号は後続APIで許可済み情報のみ付与する。
- X-Request-IDとno-storeは既存middlewareで付与する。ヘルスチェックの
  200/503応答は既存契約を維持する。認証・CSRF・冪等性は後続工程で実装する。

## 検証

既存pytestのunit/APIテストと隔離されたPostgreSQL統合テストを利用する。
読取専用トランザクションの分離レベル・書込拒否・プール返却後の設定を確認する。
Phase 4-Bでは業務テーブル・業務APIの追加や新規マイグレーションは行わない。
