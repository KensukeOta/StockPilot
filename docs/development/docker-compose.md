# Docker Compose 開発環境

- 対象: Phase 3-H / 3-I / 3-J / 3-K（ローカル開発・テスト・CI基盤）
- 初回検証日: 2026-12-04
- 更新日: 2026-12-14
- 状態: 基盤実装・動作検証済み。公開環境・業務機能の受入完了ではない。

## 1. 構成

| サービス | 役割                                     | ホスト公開               |
| -------- | ---------------------------------------- | ------------------------ |
| db       | PostgreSQL 17、永続ボリューム            | なし                     |
| redis    | Redis 7.4、一時レート制限ストア          | なし                     |
| api      | FastAPI、開発用reload                    | 127.0.0.1:8000           |
| web      | Next.js、開発サーバー                    | 127.0.0.1:3000           |
| migrate  | Alembic、migration profile               | なし                     |
| worker   | MLスモーク、ml profile                   | なし、network_mode: none |
| poc      | Next.js/FastAPI同居、追加Composeファイル | 127.0.0.1:3001           |

通常構成は4サービス。既存の単体DB・Redis開発/テスト環境とは独立する。
Python 3.12.16、Node 24.23.0、uv 0.13.13、pnpm 10.34.10。
ベースイメージはDockerfile/compose.yamlでdigest固定、依存は各lockfileで管理する。
MLのaptパッケージは個別バージョン未固定であり、完全なビット単位再現性は保証しない。

## 2. 前提と初回起動

Docker Desktop/Compose v2、bash、opensslを用意する。検証環境はIntel Mac、macOS 12.7.6、Docker Engine 28.1.1、Compose 2.35.1。Apple Siliconは未検証。Phase 3-JでLinux CIの専用テスト構成を検証済み。Phase 3-Kで既存環境の開発用Compose・ML・PoCを再検証した（pnpm更新前）。更新後のイメージ再監査は #58 で管理する。
ルートで実行する。既存の `.env.compose` がある場合は生成を省略する。

```bash
bash scripts/setup-compose.sh
docker compose --env-file .env.compose config --quiet
docker compose --env-file .env.compose up -d --wait db redis
docker compose --env-file .env.compose build api
docker compose --env-file .env.compose run --rm migrate
docker compose --env-file .env.compose build web
docker compose --env-file .env.compose up -d --wait
```

setupは秘密を乱数生成し、既存ファイルや既存DBボリュームがある場合は上書きしない。`.env.compose` は0600、Git除外。紛失時は既存DBを削除せず認証情報の復旧を検討する。
マイグレーションは明示実行する。API起動時の自動upgradeは行わない。

## 3. 通常操作

```bash
docker compose --env-file .env.compose up -d --wait
docker compose --env-file .env.compose ps -a
curl -f http://127.0.0.1:8000/api/v1/health/live
curl -f http://127.0.0.1:8000/api/v1/health/ready
curl -f http://localhost:3000/api/v1/health/live
```

Webはhttp://localhost:3000。開発用Webは `/api/v1/health/live` をNode fetchで検査する。要求タイムアウト5秒、interval 10秒、timeout 8秒、retries 12、start_period 30秒。`up --wait` でhealthyを待機する。`NEXT_TELEMETRY_DISABLED=1` を指定する。livenessは業務機能やBackend readinessの保証ではない。
APIのliveはプロセス、readyはDBリビジョン・Redis・HMAC設定を確認する。
APIとWebのソースは読み取り専用bind mountで反映する。依存・設定・マイグレーション変更時は対象イメージを再ビルドし、必要に応じてmigrateを実行する。

```bash
docker compose --env-file .env.compose stop
```

コンテナ・ネットワークの削除が必要なら `docker compose --env-file .env.compose down` を使用する。DBボリュームは保持する。`down -v`、全体pruneは禁止する（他プロジェクトの資産も保護する）。

## 4. PostgreSQL・Redis

DB名stockpilot_dev、ボリュームstockpilot-dev_postgres-data。postgresは管理者、stockpilot_ownerは移行、stockpilot_appは業務接続。appはpublic CREATE不可、alembic_versionはSELECTのみ。初期化スクリプトは専用Dockerfileで0644としてコピーし、公式entrypointからsourceされる。
TCP認証はSCRAM-SHA-256。Unixソケットのtrustは開発管理用に残す。コンテナ内部へのアクセスは信頼された開発者に限定する。pg_isreadyは認証成功を保証しない。

Redisはrequirepass、protected-mode yes、64MiB、noeviction、RDB/AOF無効、/dataはtmpfs。再起動でレート制限状態は失われる。業務データは保存しない。

### 4.1 旧Composeボリュームの認証設定更新

初期化済みボリュームにはPOSTGRES_INITDB_ARGSの変更が自動反映されない。旧環境でのみ、以下を実施する。新規環境はまず認証ルールを確認する。

```bash
docker compose --env-file .env.compose exec -T -u postgres db \
  sh -eu -c '
    file="$PGDATA/pg_hba.conf"
    backup="$file.bak.$(date +%Y%m%d%H%M%S)"
    cp -p "$file" "$backup"
    sed -E "/^[[:space:]]*host[[:space:]]/s/[[:space:]]trust([[:space:]]|$)/ scram-sha-256\1/" "$backup" > "$file"
    echo "Backup created: $backup"
  '
docker compose --env-file .env.compose exec -T db \
  psql -U postgres -d stockpilot_dev -c "SELECT line_number, type, address, auth_method, error FROM pg_hba_file_rules ORDER BY line_number;"
```

構文エラーとTCP trustが0件であることを確認してから再読み込みする。異常時はバックアップを復元し、再読み込み前に原因を調査する。

```bash
docker compose --env-file .env.compose exec -T db \
  psql -U postgres -d stockpilot_dev -c 'SELECT pg_reload_conf();'
docker compose --env-file .env.compose exec -T db \
  sh -c 'PGPASSWORD=invalid-password psql -h 127.0.0.1 -U stockpilot_app -d stockpilot_dev -w -c "SELECT 1;"'
```

誤ったパスワードは拒否されることが正常。正しい認証情報は表示せず検証する。

```bash
docker compose --env-file .env.compose exec -T db \
  sh -c 'PGPASSWORD="$DB_APP_PASSWORD" psql -h 127.0.0.1 -U stockpilot_app -d stockpilot_dev -w -c "SELECT current_user, current_database();"'
docker compose --env-file .env.compose up -d --wait
```

再作成後も認証ルール、Alembic revision、HTTP疎通を確認する。Phase 3-Iでテスト専用新規ボリュームのSCRAM初期化を確認済み。Phase 3-Kでは既存ボリュームを保持して検証した。開発用fresh clone・新規ボリューム初期化の再検証は未実施。

## 5. MLスモーク

```bash
docker compose --env-file .env.compose --profile ml build worker
docker compose --env-file .env.compose --profile ml run --rm --no-deps worker
```

人工365日、seed42、学習292/評価73。baseline MAE 4.140270、LightGBM MAE 1.957472、再現性・joblib round trip PASS。実データの予測精度・業務KPIではない。常駐予測Workerは未実装。Notebookはホストで使用する。

## 6. 同一コンテナPoC

公開構成の技術検証のみ。開発DB/Redisを共有するため公開デモとして利用しない。初回起動とmigrationを済ませてから実行する。

```bash
docker compose --env-file .env.compose stop api web
docker compose --env-file .env.compose -f compose.yaml -f compose.poc.yaml --profile poc build poc
docker compose --env-file .env.compose -f compose.yaml -f compose.poc.yaml --profile poc up -d --wait --wait-timeout 120 poc
curl -f http://127.0.0.1:3001/
curl -f http://127.0.0.1:3001/api/v1/health/live
docker port stockpilot-dev-poc-1
```

Next.jsはproduction build/start、FastAPIは127.0.0.1:8000のみ。UID/GID10001、init有効、Supervisorが両プロセスを監視し異常終了時に他方を停止する。Next.jsにはDB/Redis/HMAC等の環境変数を渡さないが、同一UID・同一コンテナでありセキュリティ境界ではない。公開ポートはホストloopbackの3001のみ。

```bash
docker compose --env-file .env.compose -f compose.yaml -f compose.poc.yaml --profile poc stop poc
docker compose --env-file .env.compose -f compose.yaml -f compose.poc.yaml --profile poc rm -f poc
docker compose --env-file .env.compose up -d --wait
```

PoCは通常構成と同時に起動しない運用とする。restartはno。ML同居、TLS、外部サービス、実負荷は未検証。

## 7. 検証結果（Phase 3-H、2026-12-04）

| 項目                    | 結果                                                  |
| ----------------------- | ----------------------------------------------------- |
| 通常起動、Web/API通信   | HTTP 200、ブラウザ確認済み                            |
| DB/Redis単独・同時停止  | live 200、ready 503、復旧後200                        |
| DB永続化                | 再起動・再作成後に確認、検証用表削除済み              |
| migration再実行         | 0001_foundation維持                                   |
| hot reload              | API/Web確認済み                                       |
| コンテナ内テスト        | Backend21、Frontend12、ML7成功、DB/Redis統合9件skip   |
| ローカル回帰            | Backend30、Frontend12、ML7成功、失敗0                 |
| 静的解析・Next.js build | 成功                                                  |
| PoC                     | 655MB、build57.1秒、観測メモリ151.5MiB                |
| PoC異常終了             | 両子プロセスの異常検知・連動停止、Frontend異常時exit1 |
| PoC正常停止             | exit0、0.4秒、復旧確認済み                            |
| 認証・権限              | Redis認証、DB権限、TCP SCRAM修正後の拒否/成功確認     |
| Git・ポート             | lockfile維持、秘密ファイル除外、loopback限定          |

ローカルcoverageはBackend91%、Frontend statements94.73%、ML97%。Backend/MLは分岐を含む指標。テスト結果はTCP認証設定修正前、修正後は接続・readiness・Git差分を再確認した。当時のStarlette非推奨警告1件はPhase 3-Iでhttpx2への変更により解消。PoCの数値は単発観測で性能受入ではない。

## 8. トラブルシューティングと安全管理

- DB初期化スクリプトのPermission denied: bind mountではなく専用Dockerfileを使用する。
- Backend buildで.python-version不足: backend/.python-versionを維持する。
- ready 503: DB/Redisの稼働、migration、HMAC設定を確認する。
- コンテナテストの環境変数混入: Backend unit fixture、Frontend testの環境分離を維持する。
- configの通常出力、inspect、環境変数には秘密が含まれる。共有しない。
- 各ビルド後に `df -h .` と `docker system df` を確認する。空き10GiB未満なら追加ビルドを中断する（暫定基準）。Phase 3-I最終観測16GiB。全体pruneは行わない。

## 9. 残存課題・引き継ぎ

| 工程        | 課題                                                                                                          |
| ----------- | ------------------------------------------------------------------------------------------------------------- |
| Phase 3-I   | 専用テスト環境、Starlette警告解消、Supervisor自動テスト、Playwrightを検証済み |
| Phase 3-J   | CI・実DB/Redis検証済み。依存監査・イメージ監査を実施し、残存課題は[CI基盤検証報告書](../testing/ci-foundation-report.md)で管理。                                                                  |
| Phase 3-K   | fresh clone/新規DBのSCRAM初期化、再現性、手順検証                                                             |
| Phase 4以降 | 業務APIの認証/CSRF、レート制限適用・lease・Redis再試行とLua部分失敗、専用物理接続での冪等処理、動的schema判定 |
| Phase 7以降 | 実予測Worker、モデル管理、障害時の終端処理                                                                    |
| Phase 8/9   | 公開TLS、秘密管理、Unixソケット認証、外部サービス、負荷・復旧・セキュリティ受入                               |

INF-003/005/008/009/018/021の基盤検証を実施した。INF-004/010/011/012/014/015/016の全要件充足は未判定。公開可否は後続工程で判断する。


## 10. 専用テスト環境（Phase 3-I）

`compose.test.yaml` は `stockpilot-test` プロジェクトを使用する。開発用Composeとはネットワーク、DB、認証情報、イメージタグを分離する。DB名はstockpilot_test、永続ボリュームはstockpilot-test_postgres-data。Redisは一時ストア。DB/Redisのホスト公開なし。

| サービス | 役割 | ホスト公開 |
| --- | --- | --- |
| db-test | PostgreSQL 17、SCRAM TCP認証 | なし |
| redis-test | Redis 7.4 | なし |
| api | APP_ENV=test、APP_RUNTIME=compose | 127.0.0.1:8100 |
| web | Dockerfile.testによるproduction build/start | 127.0.0.1:3100 |
| migrate | ownerによる明示migration | なし |
| worker | MLスモーク、ml profile、network none | なし |
| e2e | Playwright Chromium、e2e profile | なし |

初回のみ `bash scripts/setup-compose-test.sh` で秘密を生成する。既存ファイル・DBボリュームの上書きは禁止。生成ファイルは0600、Git除外。

```bash
make test-env-build
make test-env-up
make test-integration
make test-e2e
make coverage-backend-full
make test-env-down
```

共通スクリプトはComposeプロジェクト・ファイル・envファイルを固定し、既知の継承Compose変数とテスト認証変数を解除する。Docker context等すべての外部設定を隔離するものではない。信頼できるローカルDockerを使用する。

DB/Redisのhealthy確認、migration、API/Webのhealthy確認、APIコンテナからWebのトップとproxyのHTTP 200確認の順に起動する。Webのhealthcheckも両URLを検証する。起動失敗時は非ゼロで終了しE2Eを開始しない。テストイメージはソースを内包し、変更後の再ビルドが必要。停止はデータを保持するstopであり、自動削除はしない。

開発用Webのdev/HMRと異なり、テスト用Webはproduction build/startを採用する。これは公開環境の受入ではない。詳細な操作と検証結果は[テスト実施ガイド](testing.md)、[テスト基盤検証報告書](../testing/testing-foundation-report.md)を参照。

Supervisorはプロセスグループ単位で停止し、TERM待機15秒、KILL待機3秒を設定する。強制停止・異常終了はexit 1。Phase 3-Iでは独立した自動テストを追加したが、Phase 3-KでPoCの起動・内部HTTP疎通・正常停止を再確認した（pnpm更新前）。公開環境の受入と更新後の再監査は未実施。

Phase 3-Kでは開発・テストの同時稼働、別ネットワーク・別DBボリューム・別公開ポート、停止後のボリューム保持を確認した。詳細は[最終検証報告書](../testing/development-environment-finalization-report.md)を参照する。
