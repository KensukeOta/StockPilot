# StockPilot バックエンド初期設定・冪等性管理検証報告書

## 1. 報告書情報

| 項目 | 内容 |
| --- | --- |
| 対象 | Phase 4-D / v0.1.0 |
| 版 | 1.0 |
| 検証基準日 | 2026-12-27 |
| 状態 | 最終ローカル検証完了・残存リスク登録済み（PR・マージ前後CI待ち） |
| 関連Issue | #67、#33、#57、#58、#65、#68 |
| 開発ブランチ | feat/backend-setup-idempotency |
| ベース | fe67d45（Phase 4-C） |
| レビュー時HEAD | abebfef（Step 4-D-5） |
| 対象契約 | FR-005〜006、API-004〜005・053、TBL-003・015、BL-001〜002 |

本報告は提供された実行ログ、ソースアーカイブおよび静的レビューに基づく。実機のDocker・PostgreSQL・Redis等の試験はユーザー環境で実施された結果を記録する。本番公開承認、脆弱性の不存在、将来の業務テーブルを含む全受入条件の充足を意味しない。

## 2. 実装経緯・レビュー証跡

| Step | 内容 | コミット |
| --- | --- | --- |
| 4-D-3 | 店舗設定・操作履歴の永続化基盤 | ce76bdc |
| 4-D-4 | 冪等性共通サービス | 3326961 |
| 4-D-5 | 初期設定・操作結果照会API、同一オリジン中継 | abebfef |
| 4-D-6 | 最終レビュー補正、回帰試験、移行往復、依存監査 | 報告作成時点で未コミット |

- レビュー用ソース：`stockpilot-phase4-d5-source.zip`
- SHA-256：`ad2d6957ea5d1d52a6dd7ea9999178c613aadbb4e68e0a4377a74ebfc6713df4`
- 最終補正パッチ：`stockpilot-phase4-d6-review.patch`
- SHA-256：`a2357985c38004b1668ab2569bfc714d14208b12bca81b2e26bd99e88b93e5ce`
- パッチチェックサム照合・適用、フォーマットおよび回帰試験は成功。
- 報告書追加前の4-D全体差分：32ファイル、2809行追加、19行削除（未コミットの補正を含む）。
- 最終補正の未コミット差分：6ファイル、264行追加、23行削除。
- Backend、Frontend、MLの依存ロックファイルはベースから変更なし。MLのソース・Dockerfileも変更なし。
- 完全なクリーンクローンからの独立再現試験は未実施。

## 3. 実装・設計整合性

| 契約・項目 | 開発段階における確認結果 |
| --- | --- |
| TBL-003 | 固定ID 1のstore_settings、未設定初期行、内部version 1、開始日・更新者・更新日時の管理。 |
| TBL-015 | operations、BIGINT IDENTITY ALWAYS、UUID、アカウント単位複合一意制約、SHA-256指紋、作成セッション識別子、状態・結果・確定日時の整合性制約。 |
| Alembic | 0003_setup_operationsを追加、既存0001・0002を維持。共通metadata登録とreadinessの期待revision更新。 |
| FR-005 / API-004 / BL-002 | 店舗設定状態と件数を取得。REPEATABLE READ読取スナップショット、公開version、開始日変更可否を確認。実業務件数は後続工程で接続。 |
| FR-006 / API-005 / BL-001 | JST業務日付、未来日拒否、期待version、店舗設定の排他制御、冪等性キー、成功結果との同一commit。実在庫・販売に基づく変更制限の受入は後続工程。 |
| API-053 | 認証済み作成セッションに限り操作結果を照会。不存在・別セッションは404、失効・期限切れは401。照会による無操作期限延長なし。 |
| 冪等性 | 単一UUIDの検証、正規入力の指紋、PostgreSQL advisory lock、同一内容の確定結果再送、入力差異409、別セッション404。 |
| 原子性 | 操作予約・業務更新・成功結果保存を同一トランザクションで実施。通常失敗時はrollback。commit結果不明時はRESULT_UNKNOWN。 |
| セキュリティ | 認証・CSRF・メディア型・8192バイト本文制限、公開応答、秘密・内部例外を直接露出させない設計、Next.js固定経路・ヘッダー許可リスト・no-store。 |
| API設計 | v1.2でSetup DTOのcan_change_start_date、未設定時version、API-004/005/053の契約を補完。 |

操作キーの一意性はアカウント単位で維持し、照会・再送の所有権には作成セッション一致を要求する。履歴側の所有セッション識別子はセッション削除後も保持する。認証・失効確認は業務更新との競合を考慮したロック順で実施する。

同じキーによる処理が確定済みの場合は現在の業務条件・期待versionを再評価せず、保存結果を返す。実行中の未commit行が照会で見えず404となることがあるため、404を成功と扱わない。結果不明時には同一セッション・同一キーで照会・再試行する。失効後・再ログイン後には共有業務履歴を確認し、新しいキーで盲目的に再実行しない。

## 4. 最終静的レビュー

以下は本レビューで採番した指摘であり、既存の設計FIX/TBDとは別の管理識別子である。

| 指摘 | 内容 | 対応・判定 |
| --- | --- | --- |
| D-REV-001 | Next.js中継が不正なJSONオブジェクトを成功応答として扱う可能性 | Phase 4-Dの公開DTO構造、照会キー一致、問題応答基本構造・request_id一致を検証。不正応答は更新でRESULT_UNKNOWN、読取でSERVICE_UNAVAILABLE。回帰テスト成功。 |
| D-REV-002 | UUID正規表現の末尾改行境界 | 36文字の長さ確認を併用。回帰テスト成功。 |
| D-REV-003 | API-005のOpenAPI上の必須Idempotency-Key契約 | 必須のscalar UUIDを明示。実行時の重複ヘッダー検証を維持。テスト成功。 |
| D-REV-004 | サーバー側失効後に旧Cookieを再提示するHTTP試験の補完 | 旧トークンで操作結果照会・同一キーPUTとも401。別の有効セッションで設定が変更されていないことを確認する試験を追加。成功。 |
| D-REV-005 | DB権限による確定結果の不変性を過大評価する可能性 | 開発ガイドを補正。終端状態を更新しない保証は共通サービスの更新経路に限定する。 |

DBのカラム権限とCHECK制約は所有者・キー等の保護と行内整合性を提供するが、任意のSQLを発行できるアプリロールからのstatus、result_data、finished_atの更新を全面禁止するものではない。将来の共通サービス利用・DB権限見直し時にも、この保証境界を維持する。

最終レビューの補正を適用し、ユーザー環境で下記の回帰試験を完了した。操作種別追加時に公開DTO判定も拡張する必要がある。

## 5. 最終品質検証

検証環境：macOS x86_64、Linux amd64 Docker、Python 3.12.16、uv 0.13.13、Node.js v24.23.0、pnpm 10.34.10。

| 対象 | 成功件数 | カバレッジ |
| --- | ---: | --- |
| Backend単体・API（macOS） | 166 | 全体・分岐込み73%（36件除外） |
| Backend全テスト（Linux Docker） | 202 | 全体・分岐込み94% |
| Frontend | 64 | Statements 98.24%、Branches 96.96%、Functions 100%、Lines 98.71% |
| ML | 22 | 全体・分岐込み97% |
| PoC Supervisor | 17 | 全体・分岐込み96% |
| Playwright E2E | 6 | N/A |

Backend単体・APIの重複を除く成功数の合計は311件（202 + 64 + 22 + 17 + 6）。修正前の同じ集計範囲では304件（201 + 58 + 22 + 17 + 6）。

Backend全テスト15.65秒、ML 4.40秒、PoC Supervisor 4.39秒、Playwright E2E 9.7秒。

| 品質項目 | 結果 |
| --- | --- |
| Backend Ruff Lint・Format、mypy（62ソースファイル） | PASS |
| Frontend frozen lockfile install、Lint・Format・Typecheck | PASS |
| ML Ruff Lint・Format、mypy（13ソースファイル） | PASS |
| Supervisor Ruff Lint・Format、mypy（3ソースファイル） | PASS |
| PostgreSQL・Redis統合試験 | PASS |
| 同一キー並行実行、異なるキーによる期待版競合 | PASS |
| 所有権・失効・再送拒否 | PASS |
| ロールバック・再試行、commit応答喪失の模擬試験 | PASS |
| Next.js中継単体試験、既存E2E回帰 | PASS |
| 更新済みAPI・Webテストイメージビルド | PASS |
| テスト環境停止、git diff --check | PASS |
| 依存パッケージ監査 | 4件実施、3件正常、1件要対応（第7節） |
| PR必須CI、マージ後CI | 未実施 |

主要モジュールの分岐込みカバレッジ：operations/service 93%、operations/router 88%、setup/service 96%、setup/router 86%、新規永続化モデル・setup schemas 100%。Frontend setup-proxyはStatements 96.72%、Branches 95.09%、Functions 100%、Lines 98.24%。

カバレッジは実行された試験の指標であり、全契約・障害条件・安全性の証明ではない。E2E 6件は既存の認証中継・ヘルスチェックを含む回帰試験であり、未実装の初期設定業務画面の受入を意味しない。

## 6. マイグレーション往復検証

専用の破棄可能なPostgreSQL環境 `stockpilot-migration-check-20261227140135-13664` を構築して検証した。開発DB・通常テストDBをdowngradeする手順ではない。

| 項目 | 結果 |
| --- | --- |
| DB識別・空DB確認 | PASS |
| 初回upgrade（head: 0003_setup_operations） | PASS |
| 必須テーブル・店舗設定初期行・操作履歴0件 | PASS |
| アプリロールのoperations削除・所有者更新禁止 | PASS |
| アプリロールのoperations status更新権限 | PASS |
| アプリロールのstore_settings削除禁止・開始日更新権限 | PASS |
| Alembic metadata整合（初回） | PASS（差分なし） |
| 合成アカウント作成 | PASS |
| 0002_authへdowngrade | PASS |
| accounts・sessions維持、新規2テーブル削除、合成アカウント維持 | PASS |
| 再upgrade、初期行・権限確認、合成アカウント維持 | PASS |
| Alembic metadata整合（再upgrade後） | PASS（差分なし） |
| 専用container・volume・networkの削除確認 | PASS |

初回の検証スクリプトはDB識別確認後に途中終了した。R1でスクリプトの実行方法を補正して全項目を再実施し成功した。初回途中終了の根本原因は確定していない。

downgradeはstore_settings・operationsを破棄するため、実データの保持・本番ロールバック運用を保証しない。

## 7. 依存パッケージ監査・残存リスク

監査日：2026-12-27。ロックファイルの変更なしを監査前後で確認した。

| 対象 | 監査結果 | 終了コード |
| --- | --- | ---: |
| Backend macOS x86_64 | 48パッケージ・既知脆弱性および不利なプロジェクト状態なし | 0 |
| Backend Linux amd64 | 48パッケージ・既知脆弱性および不利なプロジェクト状態なし | 0 |
| Frontend | 既知脆弱性なし | 0 |
| ML Linux amd64 | 121パッケージ・既知脆弱性2件、不利なプロジェクト状態なし | 1 |

監査4件を完了したが、監査結果は3/4正常、1/4要対応である。全件クリーンではない。

| パッケージ | 脆弱性 | CVSS v4.0 | 監査時の状況 |
| --- | --- | --- | --- |
| LightGBM 4.7.0 | CVE-2026-92786 / GHSA-fhjh-xqqj-cjf5 | 8.5 HIGH | crafted text modelとSHAP予測に関する境界外書き込み。修正版は確認できていない。 |
| Pillow 13.0.0 | CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 | 5.7 MODERATE | ImageMath整数演算による例外・クラッシュ。監査時点で修正版なし。開発元は13.1.0を修正版として記載しているが正式リリース未確認。 |

アドバイザリ参照：

- https://github.com/advisories/GHSA-fhjh-xqqj-cjf5
- https://github.com/advisories/GHSA-rr9w-vmjp-9cg9
- https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9

### 7.1 現行実装への影響範囲

- LightGBMはMLの直接・実行時依存。現行smoke.pyでは合成データからLGBMRegressorを学習・予測し、同一の専用一時ディレクトリに自ら保存したモデルのみをjoblib.loadで読み込む。試験は一時成果物の削除、再現性、保存復元後の予測一致も確認する。
- 調査対象のソース・NotebookコードにSHAP処理や外部モデル読み込み経路は確認されていない。ただしjoblib.loadは信頼不能なファイルの安全な読み込み手段ではなく、読み込み後の型検査も安全な逆シリアライズを保証しない。
- PillowはnotebookグループのMatplotlib 3.11.2経由。実行時依存ツリーには含まれない。調査対象のコード・NotebookにImageMathの直接利用は確認されていない。実際のビルド済みMLイメージ内のパッケージ構成は未確認。
- 以上は静的調査の範囲内での評価であり、間接経路を含む悪用可能性の不存在を証明するものではない。

### 7.2 対応・証跡

独立した継続管理Issue #68（ML依存パッケージの残存脆弱性対応・継続監査）を作成済み。修正版の正式リリース確認、互換性確認、更新・再監査、Dockerイメージの実構成確認・再監査、モデル信頼境界、SHAP導入前の再評価を引き継ぐ。

Phase 4-DはMLに変更を加えていないため、本工程では依存ロックの変更、未正式版への更新、監査除外による抑制を行わない。本番公開前および需要予測本実装前に再評価する。

証跡はユーザー環境のリポジトリ外の監査ディレクトリ（phase4-d-dependencies-wx7oRH）に保存済み。backend-macos.txt、backend-linux-amd64.txt、frontend.txt、ml-linux-amd64.txt、environment.txt、exit-status.tsvの6ファイルのSHA-256検証に成功。報告書は監査結果の記録であり、全依存または全Dockerイメージの安全性を保証しない。

## 8. 設計課題・後続工程への引き継ぎ

| 管理項目 | 今回の対応 | 引き継ぎ |
| --- | --- | --- |
| API-TBD-002 | 操作結果のHTTP状態保存・成功再送・照会契約を実装 | CSV固有の失敗確定・再送契約は4-J。TBD全体解消は保留。 |
| API-TBD-003 | 初期設定の版競合・ロック・並行試験 | 業務データ間の競合・将来の予定連携を後続で検証。 |
| API-TBD-009 | Setup DTO・OpenAPI・照会契約補完 | 他DTO、画面項目、履歴ページ等の全体照合は継続。 |
| FIX-020 | 操作結果の作成セッション所有権、失効後の照会・再送拒否 | CSVプレビューと後続業務操作での適用は4-J等。全体解消は保留。 |
| #33 | 既存契約との照合・API設計v1.2への補完 | 全FIX/TBD・要件の残存管理の正本。 |
| #57 / #58 | 開発環境の既知警告・イメージ残存脆弱性 | 継続管理。 |
| #65 | 認証・セッションの本番運用強化 | 後続業務APIと本番環境への適用。 |
| #68 | ML残存脆弱性2件を登録 | 修正版提供・再監査まで継続。 |

### 8.1 初期設定への段階的導入

現行business_factsは既知revision 0003かつproducts/inventories/salesが未導入である場合に限り0件と扱う。未知revision、予期しないテーブル、クエリ失敗、設定行欠落を正常な0件と扱わない。

| 工程 | 必須引き継ぎ |
| --- | --- |
| 4-E | カテゴリmigrationで既知schema判定・readiness・メタデータ登録を更新し、既存setup APIの回帰試験。 |
| 4-F | 商品件数・設定状態を実テーブルから集計し、商品登録・停止等に必要なロック連携を検証。 |
| 4-G | 数量0を含む初期在庫の存在判定、店舗設定変更との競合、業務ロック順の検証。 |
| 4-I | 取消済みを含む販売実績の存在判定と開始日変更制限。 |
| 4-J | CSV確定との店舗設定ロック連携、失敗結果保存、所有権、全件原子性の検証。 |

操作種別追加時は、許可リストを持つDB制約・SQLModel、操作結果公開DTOの分岐、Next.js中継の成功DTO検証を整合して拡張する。既存操作の再送契約を破壊しない。

## 9. 検証上の制約・完了判定

- FR-005/006の実業務データに依存する全受入条件は未完了。純粋状態判定と未導入schema上のAPI実装の検証を区別する。
- commit応答喪失は例外注入による模擬試験。実ネットワーク切断試験は未実施。
- CSV固有の確定失敗保存は未実装。後続工程で対応する。
- 終端状態の不変性保証は共通サービスの更新経路に限定される。
- Docker feedbackプラグイン、iptables raw無効化設定、非既定seccomp等の既知警告は未解消。#57で管理。
- ML依存監査では2件の未解消脆弱性がある。#68で管理し、本番公開承認とは分離する。
- 最終報告書作成時点では最終補正コミット、PR、必須CI、mainへのマージ、マージ後CIは未完了。

Phase 4-Dの現在の実装範囲についてローカル品質検証、隔離DBでの移行往復、静的差分レビューと補正、監査実施・残存課題登録を完了した。残存課題と保証範囲を明示した状態で最終コミット・PRへ進む。正式な工程完了は必須CIおよびマージ後CI成功を確認した後に判定し、Issue #67へ記録する。

## 10. 関連資料・改訂履歴

- docs/planning/backend-implementation-plan.md
- docs/design/database-design.md
- docs/design/api-design.md
- docs/design/business-logic-design.md
- docs/design/security-design.md
- docs/development/backend-foundation.md
- docs/development/backend-authentication.md
- docs/development/backend-setup-idempotency.md

| 版 | 日付 | 内容 |
| --- | --- | --- |
| 1.0 | 2026-12-27 | Phase 4-D最終検証報告の初版（PR前） |
