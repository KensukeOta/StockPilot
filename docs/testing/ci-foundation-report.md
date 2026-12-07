# CI基盤 検証報告書

- 版: v1.0（レビュー対象）
- 検証期間: 2026-12-04〜2026-12-07
- 工程: Phase 3-J
- ブランチ: feat/ci-foundation
- PR: #53
- 判定: CI主要動作合格。残存リスクあり、最終レビュー・マージ前。製品受入ではない。

## 1. 目的・範囲

Phase 3-Iの品質基盤をGitHub Actionsへ統合し、PRの品質ゲート、実サービス統合、Linux上のSupervisor検証、再現可能な依存導入を確立する。CD、公開環境、業務機能受入、性能試験、強制coverage閾値は対象外。[CI運用ガイド](../development/ci.md)参照。

## 2. 検証環境と根拠

GitHub-hosted ubuntu-24.04、Python 3.12.16、uv 0.13.13、Node 24.23.0、pnpm 10.34.9、Playwright 1.65.2。ローカルはIntel Mac/macOS 12.7.6、Docker Engine 28.1.1、Compose 2.35.1。ローカル更新後の空き容量は約13GiB。根拠はユーザー提供の実行ログ、GitHub CLI出力、監査結果の記録、ff2fb40の構成ファイル。監査JSON原本は今回の文書用ZIPに含まれず、以下の監査集計は作業時の記録に基づく。

## 3. 正常系CI

初回コミット89206fc、2026-12-07 JST。

| ジョブ | Run ID | 時間 | 結果 |
| --- | --- | --- | --- |
| backend-quality | 47746199750 | 21秒 | PASS |
| supervisor-quality | 47746199750 | 19秒 | PASS |
| frontend-quality | 47746199842 | 38秒 | PASS |
| ml-quality | 47746199663 | 50秒 | PASS |
| integration-quality | 47746199849 | 2分2秒 | PASS |

| テスト | 成功 | 失敗 | coverage |
| --- | ---: | ---: | --- |
| Backend Quick | 46 | 0 | 85% |
| Backend Full | 55 | 0 | 96% |
| Frontend | 39 | 0 | 100%（設定対象4指標） |
| ML | 22 | 0 | 97% |
| Supervisor | 17 | 0 | 96% |
| E2E | 5 | 0 | 対象外 |
| 合計（重複除外） | 138 | 0 | — |

延べ184件からQuickの46件を除外。Pythonは分岐込み総合値でありNFR-041の行目標の厳密判定ではない。静的解析、Frontend production build、実DB/Redis、Chromium E2Eも成功。ローカル更新後のQuick等124件も成功。

## 4. Artifacts

| 名前 | サイズ（B） | 結果 |
| --- | ---: | --- |
| backend-reports | 2329 | 生成・期限内 |
| supervisor-reports | 1443 | 生成・期限内 |
| frontend-coverage | 30960 | 生成・期限内 |
| ml-reports | 1466 | 生成・期限内 |

Integration成功時は0件。Backend Fullはログで確認。E2E失敗時の診断ファイル生成・アップロードの一連の動作は未検証。

## 5. 異常系・復元検証

ccd62f1で一時テスト `backend/tests/unit/test_ci_negative_probe.py` を追加し、pytest.failで意図的に失敗させた。

| ジョブ | 異常系 | 復元後 | 復元後Run ID |
| --- | --- | --- | --- |
| Backend | FAIL（1 failed, 46 passed） | PASS | 47749290823 |
| Supervisor | PASS | PASS | 47749290823 |
| Frontend | PASS | PASS | 47749290713 |
| ML | PASS | PASS | 47749290792 |
| Integration | FAIL（1 failed, 55 passed） | PASS | 47749290698 |

異常系Backend run 47748790968、Integration run 47748790989で意図した失敗メッセージを確認。IntegrationはBackend Full失敗で後続E2Eへ進まない。ff2fb40でgit revertし、`git diff --exit-code 89206fc HEAD` 成功によりツリー一致を確認。復元後5ジョブ成功（20秒、13秒、37秒、34秒、2分19秒）。

## 6. 権限・品質ゲート

YAMLの読み取り権限、checkout資格情報非保持、Action完全長SHA固定、7日保持を確認。ActionタグとSHAの照合、actionlint成功を作業時に確認。main適用ルールAPIではdeletion、non_fast_forward、pull_request、required_status_checksを確認。必須5ジョブのintegration_idは15368、strict=true、レビュー会話解消必須、承認数0。異常系PRはMERGEABLEかつBLOCKED、Draft=true。Draft以外での実マージ拒否試験は行っていないため、必須チェック設定と失敗検知を根拠とする。mainへの直接push拒否試験も未実施。

## 7. 依存関係監査

更新前のuv audit（Backend全体44、runtime26、dev22、ML全体121、runtime11、dev17、notebook101）およびpnpm audit（全体/prod/dev）は既知脆弱性報告0。uv auditは実験的機能であり、OS・build依存を保証しない。jest-domを6.10.0から7.0.0へ更新し、Frontend再検証・監査成功。ESLint 9のEOLはプラグイン互換性のため残存。更新後の全依存監査の再実施は本記録では未確認。

## 8. Dockerイメージ監査

Trivy 0.77.0、linux/amd64、OS/library、全severity、precise、無視設定なし。2026-12-05〜06の更新前監査。件数は検出レコードであり一意CVE数ではない。exit 0はスキャン実行成功であり脆弱性なしを意味しない。

| 外部イメージ | 全件 | HIGH | CRITICAL |
| --- | ---: | ---: | ---: |
| uv | 10 | 0 | 0 |
| Python | 539 | 123 | 9 |
| Node | 335 | 62 | 5 |
| Playwright | 889 | 21 | 0 |
| PostgreSQL | 456 | 98 | 2 |
| Redis | 28 | 7 | 0 |
| 合計 | 2257 | 311 | 16 |

既存ローカル7イメージは3444レコード（HIGH622、CRITICAL38）。現行HEADから再buildしたものではない。Dockerfile構成監査は176 PASS、13 FAIL（非root指定6、HEALTHCHECK7）。ComposeのhealthcheckとDockerfile単体の検出は区別する。

同一更新DBでの候補比較:

| 対象 | 全件（前→候補） | HIGH | CRITICAL |
| --- | --- | --- | --- |
| Python 3.12.16 | 539→387 | 123→84 | 9→2 |
| Node 24.23.0 | 337→273 | 63→42 | 5→1 |

Nodeの比較前値はDB更新後の再測定であり初回335件と異なる。Python候補に残るCRITICALはsqlite/zlib、Nodeはzlib。候補採用はリスク低減であり全件解消ではない。Node候補には新規HIGHも存在する。Redis本体、ブラウザ、PGDG等のスキャンカバレッジは未保証。公式アドバイザリとの全件照合は未実施。

## 9. 改善内容

Python 3.12.16、Node 24.23.0、uv 0.13.13、pnpm 10.34.9へ更新し、DockerベースdigestとCI固定版を整合させた。Backend/MLはUID:GID 10001:10001、Frontend開発/テストはnode、Redisはredisを指定。PoCは既存の非root指定を維持。PostgreSQL/Playwrightは既存起動互換性を優先して維持した。Integration CIでテスト用Backend/Web/Redisを含む環境の動作を確認したが、全コンテナの実UIDや開発bind mount、ML/PoCの起動は未確認。更新後の全イメージ再スキャン・構成再監査は未確認。

## 10. 残存課題と対応方針

| 課題 | 対応方針 | 状態 |
| --- | --- | --- |
| 更新後の依存・Docker監査 | 現行digestと再buildイメージで再計測、差分評価 | 未確認 |
| 残存HIGH/CRITICAL | 修正版・公式情報・利用経路を評価、修正可能な重大リスクを優先 | 未解消 |
| 非root実行 | dev/ML/PoCの起動、UID、書込権限を確認 | 一部検証済 |
| PostgreSQL/Playwright/Redis | 更新候補と検出範囲を再評価 | 継続 |
| ESLint EOL | プラグイン互換性確認後に移行 | 継続 |
| E2E失敗時Artifact | E2E自身の失敗時に保存確認 | 未検証 |
| ローカル環境 | macOSサポート・容量制約、uv導入時checksum未確認を改善 | 継続 |
| CI強制脆弱性ゲート | 残存リスク評価と運用基準確定後に検討 | 未導入 |

監査原本は作業者のローカル監査ディレクトリに保存した記録がある。本報告書には秘密情報や生の監査JSONを含めない。リスク受容の最終承認は未実施。公開前に未解消重大リスクを再評価する。

## 11. 完了条件評価

| 項目 | 判定 |
| --- | --- |
| 4ワークフロー・5ジョブ | PASS |
| 138件回帰・coverage・通常Artifact | PASS |
| 異常検知・復元 | PASS |
| 必須チェック・権限設定 | 設定確認済（実マージ拒否試験なし） |
| 環境隔離 | 専用Composeで成功、全環境の再検証は未実施 |
| 依存・イメージ監査 | 初回実施・改善済、更新後再監査未確認 |
| 文書・残存課題 | レビュー対象 |
| PRマージ | 未完了 |

CI主要機能は合格。残存課題の扱いと最終完了判定はJ-11最終レビューおよびPRで確定する。
