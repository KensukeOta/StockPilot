# StockPilot

データ駆動型小売業務のための需要予測・在庫管理システム。

**経験や勘に頼った在庫管理から、データに基づく在庫管理へ。**

> 開発中：現在はPhase 3（開発環境構築）を進めています。
> Docker Compose開発基盤と公開構成のローカルPoCを検証済みです。
> 専用テスト環境と共通品質確認コマンドを構築し、基盤テスト138件の成功を確認済みです。
> 業務機能、需要予測モデルおよび公開デモは未実装です。

## 1. プロジェクト概要

StockPilotは、商品・売上・在庫情報を一元管理し、
需要予測と発注数量の提案を通じて、
小売企業の在庫管理業務および意思決定を支援するWebシステムです。

架空の小売企業を対象として、
業務分析、要件定義、システム設計、Webアプリケーション開発、
データ分析、機械学習および業務改善効果の検証を
一貫して行う個人開発プロジェクトです。

## 2. 解決する業務課題

| 課題             | StockPilotによる解決方針                   |
| ---------------- | ------------------------------------------ |
| 商品の欠品       | 需要予測・将来在庫推移・欠品リスクの可視化 |
| 過剰在庫         | 在庫情報と需要予測に基づく発注数量の提案   |
| 在庫数の不一致   | 在庫情報の一元管理・入出庫履歴・訂正処理   |
| 発注業務の属人化 | データに基づく発注提案・算出根拠の提示     |
| 集計業務の負担   | CSVインポート・ダッシュボード・売上分析    |

## 3. 想定顧客

| 項目           | 内容                               |
| -------------- | ---------------------------------- |
| 企業名         | 株式会社リテールプラス（架空企業） |
| 業種           | 小売業                             |
| 従業員数       | 50名                               |
| 店舗数         | 3店舗                              |
| 取扱商品数     | 約500種類                          |
| 主な取扱商品   | 日用品・食品・生活雑貨             |
| 現行の管理方法 | Excelによる売上・在庫管理          |

初期リリースでは単一店舗を対象とします。

複数店舗への対応は将来的な拡張とします。

## 4. 主な機能（実装予定）

### v0.1.0：在庫・販売管理

- ログイン・ログアウト
- 店舗の初期設定
- カテゴリ管理
- 商品管理
- 在庫管理
- 初期在庫登録
- 入荷実績登録
- 在庫調整
- 入出庫履歴
- 販売実績管理・訂正
- 販売実績CSVインポート
- 基本ダッシュボード

### v1.0.0：需要予測・発注判断支援

- 売上分析
- 商品別の需要予測
- 将来14日間の需要予測結果の可視化
- 将来在庫推移の推定
- 欠品リスクの可視化
- 発注数量の提案
- 発注提案の算出根拠の提示
- 入荷予定管理
- 予測精度の評価
- 業務改善効果の検証

StockPilotは発注業務の完全自動化を目的としません。

システムが予測結果と発注提案を提示し、
最終的な発注判断は担当者が行います。

実際の仕入先への発注はシステム外で行います。

## 5. 評価指標（KPI）

| 評価指標            | 目標値                              |
| ------------------- | ----------------------------------- |
| 欠品率              | 従来方式と比較して20%削減           |
| 平均在庫金額        | 従来方式と比較して15%削減           |
| 発注作業時間        | 従来方式と比較して50%削減           |
| 需要予測誤差（MAE） | ベースラインモデルと比較して10%改善 |

上記は企画段階で設定した目標値であり、
実際の改善実績を示すものではありません。

公開データまたは合成データを使用し、
シミュレーション、模擬業務および
時系列を考慮したモデル評価によって検証する予定です。

## 6. 技術スタック（採用予定）

### フロントエンド

| 技術         | 用途              |
| ------------ | ----------------- |
| Next.js      | Webフレームワーク |
| React        | UI                |
| TypeScript   | 型安全な開発      |
| Tailwind CSS | スタイリング      |
| Recharts     | データ可視化      |
| pnpm         | 依存関係管理      |

### バックエンド

| 技術       | 用途               |
| ---------- | ------------------ |
| Python     | 実行環境           |
| FastAPI    | REST API           |
| Pydantic   | データ検証         |
| SQLModel   | ORM                |
| SQLAlchemy | DBアクセス         |
| Alembic    | DBマイグレーション |
| uv         | 依存関係管理       |

### データベース・インフラ

| 技術           | 用途             |
| -------------- | ---------------- |
| PostgreSQL     | 業務データ管理   |
| Redis（候補）  | レート制限ストア |
| Docker         | コンテナ実行環境 |
| Docker Compose | 開発環境の統合   |
| GitHub Actions | CI               |

### データ分析・機械学習

| 技術             | 用途                 |
| ---------------- | -------------------- |
| NumPy            | 数値計算             |
| pandas           | データ処理           |
| scikit-learn     | 機械学習・モデル評価 |
| LightGBM（候補） | 需要予測モデル       |
| Matplotlib       | データ可視化         |
| JupyterLab       | 分析・実験           |

需要予測モデルはベースラインモデルとの比較評価を行い、
予測精度、業務改善効果、実行性能および保守性を
考慮して採用モデルを決定します。

### テスト・開発品質

| 技術            | 用途                        |
| --------------- | --------------------------- |
| Ruff            | Python Lint・Formatter      |
| mypy            | Python型チェック            |
| pytest          | Pythonテスト                |
| ESLint          | JavaScript・TypeScript Lint |
| Prettier        | Formatter                   |
| Vitest          | フロントエンドテスト        |
| Testing Library | コンポーネントテスト        |
| Playwright      | E2Eテスト                   |

## 7. システムアーキテクチャ（設計）

```mermaid
flowchart LR
    U[利用者] --> W[Next.js]
    W --> A[FastAPI]
    A --> D[(PostgreSQL)]
    A --> R[(Redis)]
    A -. v1.0.0 .-> I[需要予測実行基盤]
    M[オフライン分析・学習] -. モデル成果物 .-> I
```

- Webと業務APIの責務を分離する。
- 業務APIはモジュラーモノリス構成を採用する。
- PostgreSQLを業務データの正本とする。
- Redisは主にレート制限ストアとして利用する。
- ブラウザからDBへ直接接続しない。
- オフライン分析・モデル学習と業務推論を分離する。
- v0.1.0ではML依存関係を必須としない。

詳細は[システム基本設計書](docs/design/system-design.md)を参照してください。

## 8. リポジトリ構成

モノレポ構成を採用し、
フロントエンド、バックエンド、機械学習および
関連ドキュメントを単一リポジトリで管理します。

```text
StockPilot/
├── .github/
│   └── workflows/       # CI
├── backend/             # FastAPI
│   ├── app/
│   └── tests/
├── frontend/            # Next.js
├── ml/                  # データ分析・機械学習
│   ├── notebooks/
│   ├── src/
│   └── tests/
├── docs/
│   ├── planning/        # プロジェクト企画
│   ├── requirements/    # 要件定義
│   ├── design/          # 基本設計
│   ├── development/     # 開発環境・開発手順
│   ├── testing/         # テスト計画・結果
│   └── operations/      # 運用手順
├── docker/              # PostgreSQL初期化・公開構成PoC
├── scripts/             # 開発環境セットアップ
├── compose.yaml
├── compose.test.yaml
├── Makefile
├── compose.poc.yaml
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
├── .node-version
├── .python-version
├── LICENSE
└── README.md
```

各領域の詳細な内部構成および実行環境は、
後続の環境構築工程で整備します。

## 9. 開発環境

### 初期採用バージョン

| 技術       | バージョン        |
| ---------- | ----------------- |
| Python     | 3.12.16           |
| Node.js    | 24.23.0           |
| uv         | 0.13.13           |
| pnpm       | 10.34.10           |
| PostgreSQL | 17系（検証: 17.12）  |
| Redis      | 7.4系（検証: 7.4.12） |

PythonとNode.jsのバージョンは、
ルートのバージョン設定ファイルで管理します。

バックエンドと機械学習のPython環境は分離します。

依存関係の正確なバージョンは、
各環境構築工程でロックファイルに記録します。

### リポジトリ取得後の確認

リポジトリを取得し、ルートディレクトリで
以下のコマンドを実行してください。

```bash
cat .python-version
cat .node-version

uv --version
node --version
pnpm --version

docker --version
docker compose version
```

### Docker Composeによる初回起動

リポジトリルートで実行します。既存の `.env.compose` がある場合は生成手順を省略してください。

```bash
bash scripts/setup-compose.sh
docker compose --env-file .env.compose config --quiet
docker compose --env-file .env.compose up -d --wait db redis
docker compose --env-file .env.compose build api
docker compose --env-file .env.compose run --rm migrate
docker compose --env-file .env.compose build web
docker compose --env-file .env.compose up -d --wait
```

Web: http://localhost:3000 / API: http://127.0.0.1:8000。

```bash
curl -f http://127.0.0.1:8000/api/v1/health/ready
curl -f http://localhost:3000/api/v1/health/live
```

停止は `docker compose --env-file .env.compose stop`。DBボリュームと秘密情報を保持します。
`down -v` や全体の prune は実行しないでください。

MLスモーク実行、PoC、既存DBの認証設定更新、障害対応は
[Docker Compose開発ガイド](docs/development/docker-compose.md)を参照してください。
公開用設定は未完成です。

### テスト・品質確認

ローカル依存関係を準備したうえで、ルートから実行します。

```bash
make quality
# 初回のみ（既存の環境ファイルがない場合）
bash scripts/setup-compose-test.sh
make test-env-build
make test-full
make coverage-backend-full
make test-env-down
```

テスト専用Composeは `stockpilot-test` を使用し、開発環境と分離します。
ソース・依存関係変更後はテストイメージを再ビルドしてください。
詳細は[テスト実施ガイド](docs/development/testing.md)と
[テスト基盤検証報告書](docs/testing/testing-foundation-report.md)を参照してください。
CIはPhase 3-Jで構築済みです。mainへのPR・pushおよび手動実行に対応し、5ジョブを品質ゲートとします。詳細は[CI運用ガイド](docs/development/ci.md)と[CI基盤検証報告書](docs/testing/ci-foundation-report.md)を参照してください。

詳細は[開発環境定義書](docs/development/development-environment.md)を参照してください。

## 10. 開発方針

- Issue・Milestoneを使用した工程管理
- 作業ブランチによる変更管理
- Conventional Commitsに基づくコミット
- Pull Requestによる変更内容の確認
- 要件・設計・実装・テストのトレーサビリティ確保
- 自動テストおよび静的解析の活用
- 依存関係のロックファイルによる再現性確保
- 開発・テスト・公開環境の分離
- 秘密情報および実データの適切な管理
- データ分析・モデル評価の再現性確保

## 11. 開発ロードマップ

| Phase | 工程                           | 状態   |
| ----- | ------------------------------ | ------ |
| 0     | プロジェクト企画               | 完了   |
| 1     | 要件定義                       | 完了   |
| 2     | 基本設計                       | 完了   |
| 3     | 開発環境構築                   | 進行中 |
| 4     | バックエンド開発               | 未着手 |
| 5     | フロントエンド開発             | 未着手 |
| 6     | データ分析・需要予測モデル構築 | 未着手 |
| 7     | 機械学習機能の統合             | 未着手 |
| 8     | 品質保証・総合テスト           | 未着手 |
| 9     | デプロイ・公開                 | 未着手 |
| 10    | ポートフォリオ整備             | 未着手 |

基本設計はベースラインとして確定しています。

残存する設計課題は関連Issueで管理し、
実装に影響する事項は関連工程の実装前に解消します。

## 12. ドキュメント

### プロジェクト企画

- [プロジェクト企画書](docs/planning/project-proposal.md)

### 要件定義

- [業務要件定義書](docs/requirements/business-requirements.md)
- [業務フロー定義書](docs/requirements/business-flow.md)
- [機能要件定義書](docs/requirements/functional-requirements.md)
- [非機能要件定義書](docs/requirements/non-functional-requirements.md)
- [トレーサビリティマトリクス](docs/requirements/traceability-matrix.md)

### 基本設計

- [システム基本設計書](docs/design/system-design.md)
- [画面設計書](docs/design/screen-design.md)
- [データベース設計書](docs/design/database-design.md)
- [API設計書](docs/design/api-design.md)
- [認証・セキュリティ設計書](docs/design/security-design.md)
- [業務ロジック設計書](docs/design/business-logic-design.md)
- [CSVインポート設計書](docs/design/csv-import-design.md)
- [需要予測・発注提案設計書](docs/design/forecasting-design.md)
- [インフラ・運用設計書](docs/design/infrastructure-design.md)

### 開発環境

- [開発環境定義書](docs/development/development-environment.md)
- [Docker Compose開発ガイド](docs/development/docker-compose.md)
- [PostgreSQL開発ガイド](docs/development/database-development.md)
- [Redis開発ガイド](docs/development/redis-development.md)
- [ML開発ガイド](docs/development/ml-development.md)

- [テスト実施ガイド](docs/development/testing.md)

### テスト結果

- [テスト基盤検証報告書](docs/testing/testing-foundation-report.md)

## 13. ライセンス

MIT License

詳細は[LICENSE](LICENSE)を参照してください。

## 14. 注意事項

本プロジェクトは個人開発およびポートフォリオを目的としています。

想定顧客企業および業務シナリオは架空のものです。

実際の企業への導入実績や業務改善実績を
示すものではありません。

Phase 3-Kの開発環境検証・残存リスクは[開発環境最終検証報告書](docs/testing/development-environment-finalization-report.md)を参照してください。業務機能・公開環境の受入ではありません。
