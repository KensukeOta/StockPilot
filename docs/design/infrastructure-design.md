# StockPilot インフラ・運用設計書

## 1. ドキュメント情報

| 項目       | 内容            |
| ---------- | --------------- |
| バージョン | 1.1             |
| 更新日     | 2026-12-01      |
| 工程       | Phase 2-I       |
| 対象       | v0.1.0 / v1.0.0 |

参照正本：企画書・業務要件・業務フロー各v1.2、機能要件・非機能要件・RTM・システム基本設計・画面設計・DB設計・API設計・セキュリティ設計・業務処理設計・CSVインポート設計・需要予測設計各v1.0。関連箇所を照合した。要件を優先し、差異は第32章に記録する。

## 2. 本書の目的

開発・検証・公開・復旧の実行基盤を定義する。契約、構築、性能測定は本工程に含まない。

## 3. インフラ・運用設計方針

**INF-001**：単一店舗のポートフォリオ向け。月額0円を目標とし、SLAを保証しない。Mustを満たせない構成は正式公開の合格としない。費用発生は事前承認制。

## 4. 非機能要件・インフラ制約

**INF-002**：500商品、20カテゴリ、同時5利用者、730日、販売365000件、変動500000件、v1追加予定5000件・予測7000件/回を測定規模とする。温間API p95 1秒（一覧・詳細・単更新）、集計3秒、UI p95 3秒、CSV検証・確定各30秒、予測受理から終端120秒。CSVは5MiB/5000データ行。RPO/RTO各24時間はShould。コールドスタートは別記録し隠さない。

## 5. インフラ全体構成

**INF-003**：第一検証構成はNext.jsとFastAPIを同一公開コンテナに配置する（内部は別プロセス）。唯一の公開ポートはNext.js側の固定経路。v1は別プロセスWorkerを追加する。同居は資源・障害分離が弱いため実測で判断する。

```mermaid
flowchart TD
  U[Browser] -->|HTTPS| W[Next.js]
  W -->|Loopback API| A[FastAPI]
  A --> D[(PostgreSQL)]
  A --> R[(Rate limit store)]
  J[Forecast worker v1] --> D
  J --> M[Verified model artifact]
```

DBを唯一の業務データ正本とする。ローカルファイルは永続化に使わない。

## 6. 環境分離設計

**INF-004**：dev/test/demoごとにDB、Redis、秘密、アカウント、モデルを分離。CIに公開秘密を渡さない。プレビューは独立テストDBのみ。起動時に環境識別子とDB名を照合し、破壊的操作は明示許可された対象に限定。

## 7. ローカル開発環境

**INF-005**：Composeでweb/api/db/redis、ML profileでworker。Jupyterは分析時のみ。DB volumeは開発限定、loopback bind、health依存起動、uv.lock/pnpm-lock.yamlを利用。Node/Python/Postgresの対応版とイメージdigestはPhase 3で固定。Apple SiliconとCI amd64で検証。

## 8. テスト環境

**INF-006**：CIは実PostgreSQLとRedis互換サービスを一時起動しAlembic適用、fixture投入、試験後廃棄。単体は時計・外部資源差替え。性能試験は公開とは別に同等資源で実施。並列ジョブはDBを分離。

## 9. 公開環境・サービス選定

**INF-007**：次表は公式ページを参照した比較。料金情報の取得結果にはキャッシュがあり、契約直前に再確認する。

| 候補                 | 確認結果・判断                                                                                         |
| -------------------- | ------------------------------------------------------------------------------------------------------ |
| Render Free Web      | 15分無通信で停止、起動約1分、月750稼働時間/ワークスペース、一時FS。独立無料Worker不可。第一PoC候補のみ |
| Render Free Postgres | 30日で期限、バックアップ機能なし。長期公開DBに不採用                                                   |
| Neon                 | 第一DB候補。公式plans取得失敗。容量・復元・休止・接続方式未確認                                        |
| Upstash Redis Free   | 256MB、月50万コマンド、10GB帯域。カード登録で従量プランへ移る旨がある。無料のまま検証                  |
| Vercel Hobby         | 分離FE代替候補。公式ページ取得失敗。利用条件・proxy制限未確認                                          |
| Cloud Run            | 従量無料枠はあるが超過課金・通信費あり。課金承認なしでは採用しない                                     |
| その他               | Supabase、Railway、Cloudflareは予備候補。今回公式条件未確認                                            |

参照URL（2026-12-01取得試行）：https://render.com/docs/free 、https://neon.com/docs/introduction/plans 、https://upstash.com/pricing/redis 、https://vercel.com/docs/plans/hobby 、https://cloud.google.com/run/pricing 。Renderは実運用向け無料環境ではない旨を明示している。選定は趣味のデモ用途限定。規約、保存時暗号化、地域、利用停止条件も公開前の必須確認とする。

## 10. フロントエンド配置設計

**INF-008**：Next.js standalone候補。/api/v1を固定loopback upstreamに転送し任意宛先は禁止。Cookie、Origin、CSRF、Request IDを契約通り扱う。multipart上限6MiB暫定、CSV本体5MiB、proxy timeout40秒暫定。非認証画面以外はno-store。SSRでセッション延長しない。

## 11. バックエンド配置設計

**INF-009**：Uvicorn単一プロセスから開始し、supervisorが子プロセス異常を検知。API内部ポートは外部非公開。SIGTERMで新規受理停止、処理中の原子操作を可能な範囲で完了し、強制終了時はDB rollbackと冪等照合。ML CPU制限とメモリ上限をPoCで測定。

## 12. PostgreSQL構成・接続管理

**INF-010**：TLS検証付き直接接続を基準に、通常pool size 3 + overflow 2、Worker 2、CSV専用接続2、運用2を初期予算（最大11、複数replicaなら再計算）。pool待ち3秒、接続5秒、lock待ち3秒を初期候補としCSV30秒と競合試験で調整。通常書込READ COMMITTED、整合読取REPEATABLE READ。CSV操作キーのsession advisory lockは専用物理接続で失敗記録まで保持、finally解除または接続廃棄。transaction pooling経由は禁止。接続喪失時は同一キー照合しRESULT_UNKNOWNを区別。DB-TBD-009/BL-TBD-007をPhase 3で検証。

**Phase 2-Jで確定した設計契約**

FIX-032：CSVセッションadvisory lockは専用物理接続。

## 13. レート制限ストア設計

**INF-011**：SEC-017の制限値を維持し、共有原子的カウンタと期限を用いる。Lua等の原子機能を検証。TTL付きleaseは所有者照合で解放し、長時間処理では更新またはDBの一意制約で補完。ストア障害は対象操作503、上限429。秘密はサーバーのみ。毎月の実コマンド数・帯域を測る。

## 14. 需要予測Worker・ジョブ実行環境

**INF-012**：FCST-014を基準に、同居別プロセスを第一PoCとする。永続DBキューから原子的claim、全体1実行。heartbeat 5秒、無更新30秒、受理から120秒。監視は起動時・定期（暫定5秒）・状態照会時に期限切れを条件付き確定。claim tokenをSQL条件に含め遅延書込を拒否。成功済み商品は保持、残pendingをfailed。停止中は監視できないため120秒以内の終端保証は未成立。常時稼働独立Workerや外部起動型ジョブを代替とし、費用承認と追加設計が必要。人工的keepaliveで無料制約を回避しない。障害による時間超過を性能合格としない。

```mermaid
flowchart TD
  A[Accept transaction] --> Q[queued]
  Q --> C[Atomic claim]
  C --> H[Inference and heartbeat]
  H --> T[Terminal transaction]
  Q --> E[Deadline reconciliation]
  H --> E
  E --> F[Mark remaining failed]
```

claim token列は2-JでDB設計に反映する候補。監視と推論は別スレッドまたは別プロセスとしてCPU飽和試験を実施。

**Phase 2-Jで確定した設計契約**

FIX-022：120秒受入条件維持、停止中の監視不能は未検証。

## 15. モデル成果物の保存・配布

**INF-013**：小型モデルは不変コンテナに同梱を第一候補とする。Gitに無条件格納しない。版・SHA-256・前処理・ライブラリ版・学習評価記録をmanifest化。許可された成果物のみ検証後にロード。旧モデルを含む復旧用成果物を非公開保管。外部ストレージ採用時は認証・容量・費用を再評価。

## 16. ネットワーク・通信設計

**INF-014**：外部HTTPS TLS1.2以上、証明書検証、Host許可リスト、信頼済みproxyのみ転送ヘッダを受理。loopbackの平文は同一コンテナ内部のみの候補（SEC-015との明文化を2-Jで実施）。外部DB/RedisはTLS必須。CORS無効、固定Origin、CSRFを維持。公開APIへの直接接続を許さない。

## 17. 環境変数・シークレット管理

**INF-015**：以下は名称候補。実値はGit・ログ・クライアントbundleに入れない。起動時必須値を検証し不足時停止。秘密更新は旧値無効化と疎通確認を行う。

| 変数                   | 用途                 |
| ---------------------- | -------------------- |
| APP_ENV / APP_ORIGIN   | 環境識別・許可Origin |
| DATABASE_URL           | 実行DBロール         |
| MIGRATION_DATABASE_URL | 移行ジョブ限定       |
| REDIS_URL              | 共有制限ストア       |
| RATE_LIMIT_HMAC_KEY    | ログイン識別子指紋   |
| MODEL_MANIFEST_PATH    | v1採用候補manifest   |
| DEMO_MODE              | 公開デモ制約         |

.env.exampleはダミーのみ。実行・移行・運用ロールを分離。GitHub Actionsの権限は最小。

## 18. CI設計

**INF-016**：PRでruff/型検査、ESLint/tsc、pytest、Vitest、Playwright、依存監査、build、migration fresh/upgradeを実行。v1はMLテスト追加。適用可能な未緩和Criticalは停止。coverage backend80/FE70/ML80%はShould。lockfile固定、Actions SHA pin候補、外部PRに秘密なし。

## 19. CD・デプロイ設計

**INF-017**：mainの合格commitから不変artifactを構築。手動承認付き公開を初期方針とし自動デプロイを無効化。公開前quota/backup/DB互換確認。デプロイを直列化し旧版停止・移行・新版起動・readiness・smoke・公開の順とする。記録はcommit/digest/schema/model/時刻/結果。

```mermaid
flowchart TD
  P[PR CI] --> B[Build immutable artifact]
  B --> G[Manual approval]
  G --> K[Backup and drain]
  K --> M[Migration]
  M --> S[Deploy and smoke test]
  S -->|Pass| O[Open demo]
  S -->|Fail| R[Rollback decision]
```

## 20. DBマイグレーション設計

**INF-018**：Alembicを専用運用端末または隔離ジョブで実施し、アプリ起動ごとの自動upgradeは禁止。advisory lockで直列化。追加→補完→制約追加、破壊的変更は復旧検証後。Render無料環境はone-off job不可のため管理端末案を検証。

## 21. ロールバック設計

**INF-019**：アプリ旧digestへの切戻しはschema互換を確認。非互換時は公開停止しforward fixまたは承認付き復元。DB downgradeを無条件実行しない。モデル切戻しは新activation登録、既存予測の有効性再判定。復元後はセッション失効・古い実行claim失効・操作結果照合。

## 22. ログ管理設計

**INF-020**：UTC構造化ログ、request_id、操作/実行ID、結果コード、duration、release。秘密、Cookie、認証情報、CSV全行、SQL bind値は除外。保持30日候補、無料枠不足なら短縮を明記。ログの閲覧・持出しは管理者限定。

## 23. ヘルスチェック・監視設計

**INF-021**：API-054 liveはプロセスのみ、API-055 readyはDB・必要資源・schema、運用限定。v1のモデル/Worker異常は予測受付を停止し基本業務のreadyと区別。外形監視は自然な停止を妨げない頻度または手動。連続3回異常、容量70/90%、予測期限・バックアップ経過24hを警告候補。通知は管理者メール等、実配信確認が必要。

**Phase 2-Jで確定した設計契約**

FIX-018：基本業務と予測readinessを分離。

## 24. バックアップ・リストア設計

**INF-022**：毎日pg_dump custom形式を取得する運用候補。暗号化された別保管先、7日世代を初期案とする。無料の自動実行先未確定のため手動代替を明示し、RPO未達なら記録。DB版・schema・モデルdigest・時刻・checksumを台帳化。pg_restoreは隔離DBのみで試験、件数・FK・在庫/履歴整合・予定・認証・主要画面を確認。復元先切替は管理者承認、復元時点以降の消失を告知。RTO/RPOを実測する。

```mermaid
flowchart TD
  D[Database] --> B[Encrypted backup]
  B --> I[Isolated restore]
  I --> V[Integrity and smoke checks]
  V --> A[Operator approval]
  A --> C[Controlled cutover]
```

## 25. 障害対応・復旧設計

**INF-023**：検知→公開停止判断→証跡保全→原因切分け→復旧→整合確認→再公開→記録。DB/Redis障害はfail closed、結果不明は同一キー照会。Worker停止は期限監視で確定、モデル破損は推論停止。秘密漏洩は失効・変更・セッション revoke。費用異常はサービス停止。単独運用者の対応不能時間を可用性制約として明記。

## 26. 公開デモ運用設計

**INF-024**：架空データと共有アカウントのみ。共有アカウントではpreview/operation所有者判定が訪問者間分離にならないことを明示。個人情報入力禁止、機密利用不可。SEC-019の暫定上限（商品1000、販売500000、CSV20回/日、予測10回/日）を維持。日次reset候補はメンテナンス停止・drain・バックアップ・全セッション失効・新規DB seed・検証・切替。旧操作キー再送を新DBで誤実行しないよう旧セッションを拒否。公開reset APIなし。

**Phase 2-Jで確定した設計契約**

FIX-021：デモリセットは新規更新停止、処理排出、旧セッション全失効後に実施。

## 27. 定期メンテナンス・運用手順

**INF-025**：日次quota/障害/backup確認、週次依存監査、月次隔離復元試験・費用見直しを候補とする。preview期限30分・cleanup24h、session cleanup30日。業務履歴参照中のoperationを削除しない。運用手順はdocs/operationsにPhase 9までに作成。

**Phase 2-Jで確定した設計契約**

FIX-033：プレビュー期限30分・期限後24時間、ログ30日候補、予測履歴30日候補（有効・実行中・参照必要行保護）。

## 28. インフラ費用・容量管理

**INF-026**：月額0円目標。稼働時間、転送量、build、DB表+index+WAL/provider計上容量、Redis命令、モデル保管を台帳化。Redis 50万/月なら4命令/要求の仮定で125000要求/月、実計測で補正。予測履歴は7000行×10回×30日=210万行/月の上限例となるため保存期間・容量を検証し、無断削除せず新規受理停止。70%警告、90%新規重処理制限候補。無料枠を超える場合は公開停止し承認なしに課金しない。予算通知は必ずしも課金上限ではない。

## 29. インフラ・運用テスト方針

**INF-027**：以下は未実行の受入候補。Phase 3で基盤PoC、Phase 8/9で同等環境・公開確認。性能はNFRの測定条件を優先し、失敗も報告する。

| ID     | 対象          | 期待結果                   |
| ------ | ------------- | -------------------------- |
| IT-001 | 環境分離      | 公開DBへのCI接続拒否       |
| IT-002 | 再現性        | lockfileでfresh build      |
| IT-003 | Compose       | 基本profileにML不要        |
| IT-004 | Proxy         | 外部内部ポート拒否         |
| IT-005 | TLS           | 無効証明書拒否             |
| IT-006 | CSRF          | 異Origin拒否               |
| IT-007 | Secret        | bundle/logに秘密なし       |
| IT-008 | DB pool       | 上限内で競合処理           |
| IT-009 | Advisory lock | 専用接続で失敗記録まで保持 |
| IT-010 | 接続喪失      | 同一キー結果照合           |
| IT-011 | Redis原子性   | 並列上限超過拒否           |
| IT-012 | Redis停止     | 503で安全停止              |
| IT-013 | CSV境界       | 5MiB/5000行成功条件        |
| IT-014 | CSV性能       | 検証・確定各30秒以内       |
| IT-015 | API性能       | 温間p95基準達成            |
| IT-016 | UI性能        | p95 3秒以内                |
| IT-017 | Worker競合    | 全体1実行                  |
| IT-018 | Worker停止    | 期限後失敗確定             |
| IT-019 | 遅延書込      | claim不一致拒否            |
| IT-020 | 予測性能      | 500×14を120秒以内          |
| IT-021 | 資源競合      | 推論中API性能測定          |
| IT-022 | モデル破損    | 推論停止                   |
| IT-023 | モデル切戻し  | activationと有効性更新     |
| IT-024 | CI            | 失敗でmerge/release停止    |
| IT-025 | Migration     | fresh・upgrade成功         |
| IT-026 | Rollback      | schema互換確認             |
| IT-027 | Live          | プロセス状態のみ           |
| IT-028 | Ready         | DB障害時失敗               |
| IT-029 | ログ          | 秘密なし                   |
| IT-030 | Backup        | 暗号化・checksum           |
| IT-031 | Restore       | 隔離DB整合確認             |
| IT-032 | RPO/RTO       | 実測とShould判定           |
| IT-033 | デモreset     | drainとsession失効         |
| IT-034 | Quota         | 警告と安全停止             |
| IT-035 | Cold start    | 独立計測                   |
| IT-036 | 規約・課金    | 無料条件を再確認           |

## 30. リリースごとの対象範囲

**INF-028**：v0.1はweb/API/DB/Redis・CI/CD・運用・復旧。v1でWorker・モデル・予測監視を追加。公開前に各Must受入を確認し未達のまま正式リリースしない。

## 31. 関連要件・設計との対応関係

| 要件                 | 対応設計                                    |
| -------------------- | ------------------------------------------- |
| NFR-001〜004         | INF-001,002,009,019,022,023                 |
| NFR-005〜010         | INF-002,010,012,026,027                     |
| NFR-011〜015         | INF-020〜025                                |
| NFR-016〜018         | INF-004,005,018,019,022                     |
| NFR-019〜028         | INF-008,010,011,014,015,016,024             |
| NFR-029〜037         | INF-004,006,008,026,027（UI詳細は画面設計） |
| NFR-038〜044         | INF-006,016〜019,027                        |
| NFR-045〜051         | INF-012,013,016,019,021,027                 |
| CFR-002〜005         | INF-009〜012,023                            |
| FR-030〜035          | INF-002,008,010,011                         |
| FR-044〜047 / AR-007 | INF-012,013,019,021                         |

CMP-001/002/015/016/018、API-053〜055、SEC-015〜021、FCST-014/024を参照。範囲対応は実装・受入達成を意味しない。

## 32. 未決事項・後続工程への引き継ぎ

| ID          | 内容                                                        | 工程  |
| ----------- | ----------------------------------------------------------- | ----- |
| INF-TBD-001 | Neon/Vercel公式条件取得失敗、代替含め規約・容量・料金再確認 | 3/9   |
| INF-TBD-002 | 同居構成のメモリ/CPU/proxy/コールド起動PoC                  | 3     |
| INF-TBD-003 | DB pool/session lock・接続上限                              | 3     |
| INF-TBD-004 | Redis原子処理・無料quota・保存時暗号化                      | 3/9   |
| INF-TBD-005 | Worker停止中の期限確定・独立配置                            | 3/7/9 |
| INF-TBD-006 | claim token列追加・監視条件                                 | 2-J   |
| INF-TBD-007 | 同居loopbackのTLS例外明文化、proxyのAPI制限                 | 2-J/3 |
| INF-TBD-008 | backup実行先・保管容量・RPO/RTO                             | 9     |
| INF-TBD-009 | 共有デモ所有権制約とreset世代                               | 2-J/9 |
| INF-TBD-010 | 予測履歴保持・容量上限                                      | 2-J/7 |
| INF-TBD-011 | CI固定版、監視通知、ログ保持                                | 3/9   |
| INF-TBD-012 | 性能・復元・障害試験結果と公開判定                          | 8/9   |

既存資料の修正候補：DB設計TBL-021 claim token、SEC-015内部通信例外、SEC-010共有アカウント制約、API-055基本業務と予測ready区別、FCST-014停止中監視不能、RTM対応更新。FR-046の差異は2-Hから継続。既存資料は本PRで変更しない。

## 33. 完了条件

設計項目・テスト候補・関連要件・未決事項の構造確認、ユーザーレビュー、Mermaid描画確認、PRマージ。公式条件の未確認箇所は未決として承認するか再調査する。実環境構築・測定・契約は未実施。

## 34. 改訂履歴

| 版  | 日付       | 内容                                   |
| --- | ---------- | -------------------------------------- |
| 1.0 | 2026-12-01 | 初版レビュー候補                       |
| 1.1 | 2026-12-01 | Phase 2-J 整合化・本文統合（検証待ち） |
