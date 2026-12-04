# テスト・静的解析基盤 検証報告書

- 版: v1.0（レビュー対象）
- 検証日: 2026-12-04
- 工程: Phase 3-I
- ブランチ: feat/testing-foundation
- 判定: 基盤テスト合格、文書レビュー・PR前。製品受入ではない。

## 1. 目的・範囲

開発環境のテスト分類、静的解析、専用Compose、実DB/Redis、E2E、Supervisor、共通コマンドを整備し、再実行可能な品質確認基盤を確立する。業務機能、実需要予測、CI、公開環境の受入は対象外。

## 2. 検証環境

Intel Mac macOS 12.7.6、Python 3.12.11、uv 0.12.23、Node 24.16.0、pnpm 10.33.0、Make 3.81、bash 3.2.57、Docker Compose 2.35.1。Linux/amd64コンテナ、PostgreSQL 17.12、Redis 7.4.12。pytest 9.2.0、pytest-cov 7.1.0、Ruff 0.17.6、mypy 2.4.1、Vitest 4.1.12、Next.js 16.4.6、Playwright 1.65.2。最終空き容量16GiB。

## 3. 実施内容

| 工程 | 内容・結果 |
| --- | --- |
| I-1/2 | Issue・ブランチ、既存テスト調査、品質基準 |
| I-3 | Backend分類・環境隔離、httpx2移行、異常系追加 |
| I-4 | Frontend unit/component分類、mock復元、異常系追加 |
| I-5 | ML指標・人工データ・時系列分割の検証 |
| I-6 | 専用Compose、認証・ネットワーク・ボリューム分離 |
| I-7 | 実DB/Redis統合テスト |
| I-8 | Chromium E2E |
| I-9 | Supervisor単体・子プロセス検証、停止処理改善 |
| I-10 | Makefile・共通スクリプト、production test Web、異常終了検証 |
| I-11 | 最終quality/full回帰 |
| I-12 | 本報告書・操作ガイド・既存文書更新 |

## 4. 最終結果

18:53〜18:54 JSTのユーザー実行ログに基づく。make qualityとmake test-fullが成功。重複実行を加算しない。

| 領域 | 成功 | 失敗 | 備考 |
| --- | ---: | ---: | --- |
| Backend Quick | 46 | 0 | 9件選択除外 |
| Backend Integration | 9 | 0 | 46件選択除外 |
| Frontend | 39 | 0 | unit34、component5 |
| ML | 22 | 0 | unit21、integration1 |
| Supervisor | 17 | 0 | unit10、process7 |
| E2E | 5 | 0 | Chromium |
| 合計 | 138 | 0 | 実行対象のskip 0 |

Lint、format-check、typecheckは4領域成功。Next.js production build成功。Git diff --check成功。テスト4サービスhealthy、開発用ComposeとHolyLandは停止状態。ローカルbuildは.env.localを読み込んでおり、fresh clone検証ではない。

## 5. カバレッジ

以前の工程で取得した実測値（最終回帰時の再測定ではない）。

| 領域 | 値 | 指標 |
| --- | ---: | --- |
| Backend Quick | 85% | 分岐込み総合 |
| Backend Full | 96% | 分岐込み総合 |
| Frontend | 100% | 5対象ファイルの4指標すべて |
| ML | 97% | 分岐込み総合 |
| Supervisor | 96% | 分岐込み、subprocess計測を含む既報値 |

NFR-041は行カバレッジのShould目標である。上記の総合値は行値そのものではないため、厳密な行目標の判定は行別の計測結果を記録して行う。現時点の計測範囲は良好だが、未実装業務コードやFrontend設定外のファイルを含む全製品の網羅性は保証しない。範囲と除外は[テスト実施ガイド](../development/testing.md)参照。

## 6. 環境分離・異常系検証

| 項目 | 結果 |
| --- | --- |
| 専用DB新規初期化 | TCP SCRAM、誤パスワード拒否、正しい接続成功 |
| migration再実行 | 0001_foundation維持 |
| 開発/テスト同時起動 | 両環境HTTP 200、別ネットワーク・別ボリューム・別認証情報 |
| 相互接続 | 相手のDNS・認証情報での接続不可、検証データ分離 |
| DB/Redis停止 | テストready503、開発側影響なし、復旧後200 |
| E2E Web起動 | production build/start、両URL200、再起動後5件成功 |
| 不正コマンド・引数 | exit2 |
| envファイル欠落 | exit1、復元確認 |
| 継承設定混入 | 不正Compose変数・認証変数を解除し統合9件成功 |
| Web起動失敗 | exit1、E2E未実行、設定復元後5件成功 |
| Git除外 | 秘密ファイル・テスト生成物を除外 |

## 7. 発生した問題と対処

Starletteのhttpx非推奨警告はhttpx2へ移行し解消。MLのpandas dayofweek警告はday_of_weekへ変更。E2Eのdev HMR origin問題に対してallowedDevOriginsを限定設定し、最終的に専用Webをproduction build/startへ変更、healthcheckと起動前確認を追加した。SupervisorのmacOS EPERMは消滅とみなさず待機・停止処理を改善した。最終macOS回帰17件成功。実行環境固有のプロセス挙動、PID再利用、グループ外に離脱した子プロセスは残存リスク。

## 8. 品質基準の判定

| 基準 | 判定 |
| --- | --- |
| QA-001〜005 テスト・lint・format・型・build | PASS |
| QA-006〜007 環境・テストデータ分離 | 基盤範囲PASS |
| QA-008 再現性 | lock・反復実行PASS、fresh cloneは未実施 |
| QA-009 秘密・生成物 | 除外確認、最終staged差分確認はPR前 |
| QA-010 警告 | Python警告解消、Docker・依存警告残存 |
| QA-011〜013 coverage | 計測済み、厳密な行指標は別途記録 |
| QA-014 CI準備 | コマンド整備済み、CI実行は未実施 |
| QA-015 文書 | 作成済み、最終レビュー待ち |

QAは工程内の確認基準であり新規NFRではない。NFR-038〜040/043の基盤を検証したが、業務機能の全受入は未判定。NFR-042はPhase 3-Jで検証する。

## 9. 残存課題

| ID | 内容 | 対応工程 |
| --- | --- | --- |
| I-TBD-001 | GitHub Actions、実DB/Redis、E2E、SupervisorのCI実行 | 3-J |
| I-TBD-002 | jest-dom 6.10.0非推奨、ESLint 9.39.5サポート終了、依存・イメージ監査 | 3-J |
| I-TBD-003 | Docker feedback plugin欠落、DOCKER_INSECURE_NO_IPTABLES_RAW、非標準seccompの原因・影響確認 | 3-K / 公開前 |
| I-TBD-004 | fresh clone、開発DB新規SCRAM、更新後PoC全体の再検証 | 3-K以降 |
| I-TBD-005 | テストイメージの更新忘れ防止、Docker context等の外部設定、並行実行制御 | 3-J以降 |
| I-TBD-006 | 行coverageの個別記録・対象拡大 | 3-J / 各実装工程 |
| I-TBD-007 | 業務API/画面/MLテスト、Redis再試行・Lua部分失敗・lease、専用物理接続 | 4〜7 |
| I-TBD-008 | Firefox/WebKit、性能・セキュリティ・復旧・公開Supervisor | 8〜9 |

Docker警告はテスト失敗ではないが、安全性への影響がないと断定しない。依存警告の一律抑制や無計画な更新は行わない。ディスク容量に配慮し不要な再ビルドや全体pruneを避ける。

## 10. 結論・引き継ぎ

基盤の最終回帰138件は全成功。共通コマンドと専用環境を次工程で再利用する。Phase 3-Iの正式完了は文書確認、コミット、PR、後処理後とする。Phase 3-JではCIの実行結果と失敗時の停止、秘密情報の取り扱いを検証する。
