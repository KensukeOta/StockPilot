# 開発環境最終検証報告書

- 対象: Phase 3-K / Issue #54
- 記録日: 2026-12-14
- 状態: ローカル検証・監査完了、最終PRのCI・レビュー・マージ待ち
- 基準コミット: `3e049c84c643e02432e7e4f9ff8eb1d201abbc16`（Phase 3-J、PR #53）
- 根拠: 2026-12-07〜14の提供端末ログ、構成ファイル、監査集計・保存結果。監査JSON原本は文書作成用ZIPに含まれない。

## 1. 目的と範囲

業務機能実装に先立ち、開発環境の起動、サービス連携、環境分離、権限、再現性、セキュリティ管理を確認する。業務機能の受入、性能保証、公開環境の安全性、完全なfresh cloneの再現性は本報告の保証範囲外とする。

## 2. 検証環境

| 項目 | 値 |
| --- | --- |
| ホスト | Intel Mac / macOS 12.7.6 |
| Docker / Compose | 28.1.1 / 2.35.1 |
| Python / uv | 3.12.16 / 0.13.13 |
| Node.js / pnpm | 24.23.0 / 10.34.9（12月14日に10.34.10へ更新） |
| PostgreSQL / Redis | 17.12 / 7.4系 |
| Trivy | 0.77.0 |
| 空き容量 | 開始時19 GiB、12月11日7.2 GiB、12月12日6.7 GiB、12月14日11 GiB |

既存のenv・DBボリュームを使用し、他プロジェクトを含む一括pruneやデータ削除は行わない。

## 3. Docker動作検証（12月8日）

| 対象 | 結果 |
| --- | --- |
| 開発DB/API/Web | ビルド成功、DB/Redis/API healthy、API live/ready HTTP 200 |
| 開発Web | 初回HTTP接続失敗、再試行で成功。起動待ち不足の可能性（原因未確定） |
| ML | ビルド成功、Python/uv採用版、UID:GID 10001:10001、/app書き込み成功 |
| PoC | ビルド成功、healthy、内部API live/ready・Web live、ホスト3001 live成功、exit 0で停止 |
| テストDB/API/Web | ビルド成功、make test-env-up成功、全4サービスhealthy |

開発Webにliveness healthcheckと `NEXT_TELEMETRY_DISABLED=1` を追加。再作成後healthy、HTTP 200、環境変数1を確認した。外部通信の実測は行っていない。PoCはUID:GID 10001:10001、停止時OOMなし、Supervisorによる子プロセス停止を確認した。いずれもpnpm更新前のイメージでの結果である。

### MLスモーク

人工365日、seed42、学習292日・評価73日。network_mode none、デフォルト経路なし、外部TCP接続失敗を確認。

| モデル | MAE | RMSE |
| --- | ---: | ---: |
| DummyRegressor | 4.140270 | 5.409212 |
| LightGBM | 1.957472 | 2.404798 |

再現性・joblib round tripはPASS。実データの需要予測精度ではない。

## 4. 連携・権限・環境分離

APIはUID:GID 10001:10001、Webは1000:1000、Redisは999:1000。API/Webの/app書き込み、APIからDBへの実接続、Redis認証PING、WebからAPI readinessへの直接HTTP接続を確認。DB接続ユーザーstockpilot_appはsuperuser/createdb/createrole権限なし。PostgreSQL稼働プロセスUID999を確認したが初期entrypointのroot実行を否定するものではない。Redis未認証接続はNOAUTH。DB/Redisのホスト公開なし。

| 項目 | 開発 | テスト |
| --- | --- | --- |
| Compose project | stockpilot-dev | stockpilot-test |
| Network | stockpilot-dev_default | stockpilot-test_default |
| DB volume | stockpilot-dev_postgres-data | stockpilot-test_postgres-data |
| 実接続DB | stockpilot_dev | stockpilot_test |
| API / Web | 127.0.0.1:8000 / 3000 | 127.0.0.1:8100 / 3100 |

同時稼働、実接続先、Redis認証、HTTP疎通を確認。停止後もボリュームを保持した。テストWebのexit 143はSIGTERMと整合するが内部の正常終了は未検証。敵対的な隔離試験ではない。

## 5. セキュリティ再監査

### 依存関係

12月8日: Backend `uv audit --locked`（44監査）、Frontend `pnpm audit`、ML `uv audit --locked --python-version 3.12.16 --python-platform x86_64-unknown-linux-gnu`（121監査）は検出なし。12月14日のFrontend再監査も検出なし。原本ログは保存時に存在せず、端末ログに基づく要約を保存した。

### イメージ監査（12月11日、linux/amd64）

Trivy OS/library、全severity、precise、更新済みDBで実施。件数は検出レコードであり、固有CVE数や悪用可能件数ではない。exit 0は監査処理成功であり脆弱性ゼロではない。

| 外部イメージ | 全件 | HIGH | CRITICAL |
| --- | ---: | ---: | ---: |
| uv | 2 | 0 | 0 |
| Python | 398 | 85 | 2 |
| Node | 284 | 46 | 1 |
| Playwright | 981 | 33 | 0 |
| PostgreSQL | 483 | 102 | 2 |
| Redis | 28 | 7 | 0 |
| 合計 | 2176 | 273 | 5 |

| ビルド済みイメージ | 全件 | HIGH | CRITICAL |
| --- | ---: | ---: | ---: |
| 開発Backend | 400 | 85 | 2 |
| 開発Frontend | 314 | 70 | 2 |
| 開発ML | 407 | 85 | 2 |
| 開発PostgreSQL | 483 | 102 | 2 |
| PoC | 398 | 85 | 2 |
| テストBackend | 400 | 85 | 2 |
| テストFrontend | 314 | 70 | 2 |
| テストPostgreSQL | 483 | 102 | 2 |
| 合計 | 3199 | 684 | 16 |

Phase 3-J外部監査は2257件、HIGH311、CRITICAL16。DB更新時点が異なるため差をすべて構成変更の効果とはみなさない。最新テストML・E2Eの個別再ビルド・監査は未実施。

### Dockerfile構成監査（12月12日）

7ファイル、180 PASS / 9 FAIL。HIGH 2（PostgreSQL/Playwrightのroot）、LOW 7（Dockerfile HEALTHCHECKなし）。Phase 3-Jの176 PASS / 13 FAILから改善。PostgreSQLの公式entrypoint互換性を維持、Playwrightはテスト専用として非root化を後続課題とする。長時間稼働サービスのCompose healthcheckと一時実行コンテナを区別する。単独起動時のhealthcheckは保証しない。

### uv完全性（12月12日）

公式uv 0.13.13 x86_64-apple-darwinアーカイブのSHA-256一致、インストール済みuv/uvxと公式展開物のSHA-256一致を確認。過去のインストーラースクリプト自体の完全性を遡及証明するものではない。

### pnpm修正（12月14日）

公式npm配布アーカイブ内cross-spawnは10.34.9で7.0.6、10.34.10で7.1.2。Trivyの修正版情報を満たすためCI、packageManager、4 Dockerfileの計6ファイルを更新した。ホスト全体のpnpmは変更せずnpm execで検証した。

| 検証 | 結果 |
| --- | --- |
| frozen install | PASS、lockfile差分なし |
| lint / format / typecheck | PASS |
| Vitest | 5ファイル、39/39 PASS、2.03秒 |
| coverage | 設定対象の全4指標100% |
| pnpm audit | 検出なし |
| git diff --check | PASS |

更新後のDockerイメージの再監査は未実施。依存監査はグローバルpnpm内の脆弱性解消を証明しない。

## 6. 残存リスク・引き継ぎ

| 対象 | 方針 |
| --- | --- |
| CVE-2026-137199 / cross-spawn | 構成更新済み、イメージ再監査待ち（#58） |
| CVE-2025-68121 / gosu Go stdlib | postgres:17のdigest変更なし、公式更新待ち（#58） |
| CVE-2025-7458 / libsqlite3-0 | スキャン時修正版情報なし（#58） |
| CVE-2023-45853 / zlib1g | スキャン時will_not_fix（#58） |
| CVE-2026-6653 / libxml2 | スキャン時修正版情報なし（#58） |
| HIGH検出・root指摘・未監査イメージ | 優先度評価と再監査（#58） |
| seccomp unconfined / DOCKER_INSECURE_NO_IPTABLES_RAW | 原因・影響未特定、デーモン変更なし（#57） |
| macOSサポート・ディスク容量 | 安全な環境改善（#57） |
| ESLint移行 | #55 |
| CI監査自動化・診断artifact | #56 |
| 基本設計残存課題 | #33 |

脆弱性の悪用可能性は未評価の部分が残る。公開前に再評価する。GitHub-hosted runnerにローカルデーモンと同じ警告が存在するとは判断しない。

## 7. 証跡管理

リポジトリ外 `~/Documents/StockPilot/audits/phase3-k-final-20261214-153934` に31 MBを保存。監査JSON、イメージマニフェスト、構成監査、警告、構成差分、配布物照合、依存監査要約、制約を含む。SHA256SUMS.txt対象25ファイルすべてOK。チェックサムは保存時の整合性確認であり独立した署名ではない。監査原本・配布バイナリをGitに追加しない。

## 8. 最終判定

開発環境の主要動作と分離、監査、修正可能な優先対象への構成変更、残存課題の追跡を確認した。業務機能実装への移行は、最終PRで5品質ジョブの成功、差分レビュー、マージを確認した後に判定する。

- [x] 開発・テスト環境の動作と分離確認
- [x] ML・PoCの動作確認（pnpm更新前）
- [x] セキュリティ再監査・証跡保存・残存リスク登録
- [x] pnpm更新後のFrontendローカル回帰
- [ ] ドキュメント差分レビュー
- [ ] 最終PRのCI・マージ

完全なクリーンクローン、Notebook再実行、更新後の開発Web/PoCイメージ再ビルド・再監査、公開環境受入は未実施。Phase 3完了はこれらの無条件な保証を意味しない。
