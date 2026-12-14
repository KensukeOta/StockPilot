# テスト実施ガイド

- 版: v1.2（レビュー対象）
- 更新日: 2026-12-14
- 対象: Phase 3-I以降の開発者向け基盤テスト

## 1. 目的と前提

要件NFR-038〜043を支えるテスト・静的解析の共通手順を定める。現時点では業務機能の受入ではない。Python 3.12.16、uv 0.13.13、Node 24.23.0、pnpm 10.34.9（Phase 3-J検証時。現行10.34.10）、GNU Make 3.81以上を想定（3.81で検証）、bash 3.2、Docker Compose 2.35.1で検証した。MLのmacOS実行にはlibompが必要。環境詳細は[開発環境定義書](development-environment.md)を参照。

## 2. 初回準備

ルートから実行する。backendとMLの仮想環境は独立し、Supervisorはbackendの仮想環境を利用する。

```bash
(cd backend && uv sync --locked)
(cd frontend && pnpm install --frozen-lockfile)
(cd ml && uv sync --locked --group notebook)
make help
```

Notebook依存を保持するためMLのホスト操作では `--group notebook` を付ける。依存更新は意図的な変更としてlockfileをレビューする。

## 3. 共通コマンド

| コマンド | 内容 |
| --- | --- |
| make lint | Ruff、ESLint |
| make format | Ruff format、Prettierによる書き換え |
| make format-check | 非破壊の整形チェック |
| make typecheck | mypy、Next typegen、tsc |
| make build | Next.js production build |
| make quality | lint、format-check、typecheck、build、Quick |
| make test | Backend Quick、Frontend、ML、Supervisor |
| make test-backend | unitまたはapi |
| make test-frontend | Vitest全件 |
| make test-ml | ML全件（人工データ学習含む） |
| make test-supervisor | Supervisor単体・プロセステスト |
| make coverage | ローカル4領域のcoverage |
| make test-env-build | 専用イメージを順次build |
| make test-env-up | 専用環境起動・migration・readiness |
| make test-env-down | 専用環境停止、データ保持 |
| make test-integration | 実DB/Redisテスト |
| make test-e2e | Chromium E2E |
| make coverage-backend-full | 実サービス込みBackend全件coverage |
| make test-full | Quick、Integration、E2E |

Makeは並列化せず、失敗時に後続を中断する。test-fullは静的解析・coverage・イメージ再ビルドを含まない。qualityとtest-fullの両方をPR前に実行する。formatは変更を生むため差分確認する。

## 4. テスト分類と追加方針

Backendはtests/unitをunit、test_health.pyをapi、DB/Redisの各統合ファイルをintegrationとして収集時に分類する。新しい統合ファイルはconftest.pyの分類を更新する。未分類はエラー。unit/apiは設定環境変数とopt-inを除去し、実サービスに依存しない。統合テストは明示opt-inとtest接続先の検証を必須とする。

Frontendはtests/unitとtests/componentsをVitestで実行し、標準node、コンポーネントは個別jsdom指定。mock/global/envを復元する。E2Eは別のtests/e2e。MLはunitとintegration（人工データの学習・保存復元）を分離する。Supervisorはdocker/poc/testsに置き、実サービスを起動せず軽量子プロセスで終了処理を検証する。

正常系、異常系、境界値、状態遷移、並行処理、権限をリスクに応じ追加する。Pythonテストは `-W error` を使用し、警告の一律抑制は行わない。依存インストールやDockerの警告は別途記録する。

## 5. 専用Composeテスト

初回のみ、既存の.env.compose.testと専用DBボリュームがないことを確認して生成する。

```bash
bash scripts/setup-compose-test.sh
make test-env-build
make test-env-up
make test-integration
make test-e2e
make coverage-backend-full
make test-env-down
```

ソース・依存・設定変更後は関連イメージを再ビルドする。開発環境のDBや認証情報を流用しない。詳細は[Docker Compose開発ガイド](docker-compose.md)を参照。DB統合は一時表・専用advisory lock、RedisはUUID付き短寿命キーを使用する。Redis障害テストの一部はmockであり実障害全体を保証しない。

E2EはPlaywright 1.65.2、Chromium、1 worker、retry 0、30秒timeout。E2E_BASE_URLはhttp://web:3000のみ許可。初期表示、通信中ボタン無効、実APIとrequest ID、503模擬失敗から再試行、375×812の表示を確認する。失敗時trace/screenshotはfrontend/test-resultsに保存しGit除外する。実行前にWebのhealthyとHTTP 200を確認する。

## 6. カバレッジ

| 対象 | 計測範囲 | 指標 |
| --- | --- | --- |
| Backend | app | 行・分岐を含むcoverage.py |
| Frontend | vitest.config.mtsの5パターン（現時点5ファイル） | statements、branches、functions、lines |
| ML | stockpilot_ml | 行・分岐を含むcoverage.py |
| Supervisor | supervisor | 行・分岐、subprocess patch |

テストコード、外部ライブラリ、生成物、Notebookは上記対象外。Frontendのlayout/page等、設定パターン外のコードは現時点未計測であり、今後対象を見直す。QuickとFullのBackend値は区別する。NFR-041の行目標はBackend80%、Frontend70%、ML主要処理80%（v1.0.0から）でShould。分岐込み総合値を厳密な行値と同一視しない。目標未達時は理由・影響・改善を記録する。数値だけで業務ルールの網羅性を判断しない。

## 7. PR前の確認と障害対応

```bash
make quality
make test-env-build
make test-full
make coverage
make coverage-backend-full
make test-env-down
git diff --check
git status --short
```

実行結果・失敗原因・再実行結果をPRに記録する。失敗時はログと対象サービスの状態を確認し、原因を修正して再実行する。テスト環境は自動停止しない。秘密を含むconfig/inspect/env出力を共有しない。空き容量10GiB未満では追加buildを中断する。全体prune、down -vは禁止。Dockerの警告や依存非推奨は[検証報告書](../testing/testing-foundation-report.md)に記録する。

## 8. 後続工程

CIはPhase 3-Jで導入済み。詳細は[CI運用ガイド](ci.md)と[CI基盤検証報告書](../testing/ci-foundation-report.md)を参照。fresh cloneは3-K。業務API・画面・予測のテストは各実装工程で追加し、Phase 8で総合受入を行う。公開構成のセキュリティ・性能・復旧は別途検証する。

Phase 3-Kではpnpm 10.34.10でFrontendのfrozen install、lint、format、typecheck、39テスト（設定対象coverage全指標100%）、依存監査を確認した。全体回帰は最終PRのCIで確認する。詳細は[最終検証報告書](../testing/development-environment-finalization-report.md)を参照する。
