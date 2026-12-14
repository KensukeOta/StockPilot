# CI運用ガイド

- 版: v1.1（レビュー対象）
- 更新日: 2026-12-14
- 対象: Phase 3-J以降

## 1. 目的と範囲

PRとmain更新時に静的解析、テスト、ビルドを自動実行し、変更の品質を確認する。NFR-038〜043およびインフラ設計のCI方針を支える。業務機能の受入、CD、公開環境へのデプロイ、性能試験、カバレッジ強制閾値は対象外。[テスト実施ガイド](testing.md)、[検証報告書](../testing/ci-foundation-report.md)を参照。

## 2. ワークフロー構成

全ジョブはGitHub-hosted ubuntu-24.04で実行する。

| ファイル | ジョブ（必須チェック） | 実行内容 | timeout |
| --- | --- | --- | ---: |
| backend-ci.yml | backend-quality | Ruff、format、mypy、unit/api、coverage | 10分 |
| backend-ci.yml | supervisor-quality | Ruff、format、mypy、単体・子プロセステスト、coverage | 10分 |
| frontend-ci.yml | frontend-quality | ESLint、Prettier、typecheck、Vitest、production build | 15分 |
| ml-ci.yml | ml-quality | Ruff、format、mypy、人工データ学習を含むpytest、coverage | 15分 |
| integration-ci.yml | integration-quality | 専用Compose、Backend全件、Chromium E2E | 30分 |

実装は `.github/workflows/` を正とする。各ジョブは独立し、ジョブ内では前段失敗時に通常の後続処理を停止する。

## 3. 実行条件と依存関係

全ワークフローはmain宛てpull_request、mainへのpush、workflow_dispatchで起動する。パスによる除外は設けない。同一ワークフロー・PR番号（PR以外はref）単位で古い実行をキャンセルする。

| 項目 | 固定値・方針 |
| --- | --- |
| Python / uv | 3.12.16 / 0.13.13 |
| Node.js / pnpm | 24.23.0 / 10.34.10 |
| Backend | uv sync --locked |
| ML | uv sync --locked --group notebook、libgomp1を導入 |
| Frontend | pnpm install --frozen-lockfile |
| Supervisor | Backendの仮想環境を使用 |
| Docker | 外部ベースイメージをdigest固定 |

uvのキャッシュは各uv.lock、pnpmのキャッシュはfrontend/pnpm-lock.yamlを参照する。キャッシュは依存の固定に代わるものではない。OSパッケージやrunnerイメージ全体の完全固定は行っていない。

## 4. テストとカバレッジ

| 領域 | 基準件数 | 計測対象 |
| --- | ---: | --- |
| Backend Quick | 46 | app、unit/api |
| Backend Full | 55 | app、実DB/Redisを含む |
| Frontend | 39 | Vitest設定対象 |
| ML | 22 | stockpilot_ml |
| Supervisor | 17 | supervisor |
| E2E | 5 | Chromium |

延べ184件、Quickの重複46件を除き138件（Phase 3-J時点）。Pythonは警告をエラーとして扱う。Pythonの総合coverageは分岐込みであり、Frontendの100%は設定対象に限定される。NFR-041の行目標とは区別し、強制閾値は未導入とする。

## 5. Artifactsとログ

| Artifact | 内容 | 条件 |
| --- | --- | --- |
| backend-reports | coverage.xml、test-results.xml | キャンセル以外 |
| supervisor-reports | coverage.xml、test-results.xml | キャンセル以外 |
| frontend-coverage | frontend/coverage/ | キャンセル以外 |
| ml-reports | coverage.xml、test-results.xml | キャンセル以外 |
| e2e-diagnostics | frontend/test-results/ | Integration失敗時、存在する場合 |

保持期間は7日。通常レポートが存在しない場合は警告、E2E診断が存在しない場合は無視する。IntegrationのBackend Full coverageはログに出力する。成功時にIntegration Artifactがないことは異常ではない。ログ・Artifactに秘密や実データを含めない。

## 6. Integration環境の隔離

`scripts/setup-compose-test.sh` で専用認証情報を生成し、値をマスクする。`stockpilot-test`、`compose.test.yaml`、`.env.compose.test` を使用し、db-test/api/web/e2eをビルドする。`make coverage-backend-full` の後に `make test-e2e` を実行する。失敗時にサービス状態を収集し、always条件で専用環境のボリューム・孤立コンテナを削除しenvを除去する（強制停止等での完遂は保証しない）。

CIのボリューム削除は使い捨てrunnerの専用環境に限定する。ローカルの開発DBや他プロジェクトに同じ削除操作を適用しない。MLコンテナとPoCイメージのビルド・起動はこのジョブの対象外。

## 7. セキュリティとブランチ保護

全ワークフローのpermissionsはcontents: read、checkoutはpersist-credentials: false。外部Actionは完全長コミットSHAで固定する。使用するActionはcheckout、setup-uv、setup-node、pnpm/action-setup、upload-artifact。更新時はタグとSHAの対応、権限、変更内容をレビューする。リポジトリ設定では指定Actionのみ許可、完全長SHA必須、外部コントリビューターの実行承認、既定読み取り権限、ActionsによるPR作成・承認禁止を設定する。

mainのRulesetでは削除・非fast-forward更新を禁止し、PR経由、未解決レビュー会話の解消、5必須チェック（GitHub Actions提供元）、最新mainとの同期を要求する。個人開発のため承認数は0。merge/squash/rebaseを許可する。CI失敗を回避するためにルールを解除しない。

## 8. 開発者向け運用

PR前は関連するローカル検証を実施する。全体確認は `make quality`、`make test-env-build`、`make test-full`、`make coverage`、`make coverage-backend-full` を利用し、終了後 `make test-env-down` を実行する。詳細はテスト実施ガイドを参照。PRを作成・更新し、Checksで全5ジョブを確認する。失敗時は原因を修正してpushし、全必須チェックが成功してからマージする。

```bash
gh pr checks <PR番号>
gh run list --branch <ブランチ名>
gh run view <run-id> --log-failed
gh run download <run-id> --name <artifact-name>
```

GitHub CLIは任意であり、ブラウザのActions/Checksでも確認できる。

## 9. 障害対応と保守

| 症状 | 対応 |
| --- | --- |
| lock不整合 | 固定版を確認し、意図的な依存更新のみlockを変更 |
| lint/typecheck失敗 | 対象領域で再現・修正。チェックを無効化しない |
| ML OpenMP失敗 | libgomp1と依存の導入ログを確認 |
| Integration失敗 | build、migration、health、テストログ、サービス状態を確認 |
| E2E失敗 | 診断Artifactがあればtrace/screenshotを確認 |
| Required check未報告 | トリガー、Action許可設定、ジョブ名、実行承認を確認 |
| 容量不足 | 対象環境のみ整理し、全体pruneを避ける |

依存・イメージ監査は現時点で手動実施する。脆弱性の修正可否、影響、残存リスクを記録し、無条件の無視設定は設けない。CIに脆弱性スキャンの強制ゲートは未導入。変更後の監査と未検証事項は検証報告書で管理する。

Phase 3-Kでpnpmを更新した。上記のPhase 3-J実績は更新前の記録であり、更新後のCI結果はPRで確認する。Integration CIはテスト用DB/API/Web/E2Eを対象とし、開発用Web・PoC・MLコンテナの再ビルドや脆弱性再監査を代替しない。残存監査は #58、自動化は #56 で管理する。
