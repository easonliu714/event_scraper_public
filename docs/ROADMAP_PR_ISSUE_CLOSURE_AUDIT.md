# 活動暨售票雷達｜Roadmap、PR、Issue 稽核（GOV-02 候選）

> GOV-02 精簡候選，僅獨立遷移分支，未切換權威；現行 PR #8 及最新 Owner/GitHub 證據仍有效。以下為現行導航的第一版，不是所有歷史子 Gate 的語義驗收。原始文件完整保留於 a9a0839c7cb10aa97a4555ca587473de831174d2，所有歷史 PASS、HOLD、撤銷、已消耗 Attempt 依原始 scope。未映射狀態 UNKNOWN，禁止用候選重新授權或重做。

## CURRENT（唯一交易入口，切換前須重新定位）
- Source main 4d207948526cd6a6e8ecd79ecd1251dcf44b31e8；歷史協作 main：Preview 03e515d65e827d5ed67fe341d079907a96bf784a；ShowNews 85fed3e85ff5deff479a85b8d692aa9e6d2bdcad。
- 工程 Draft [#243](https://github.com/easonliu714/event_scraper_public/pull/243) HEAD 46a38bb68650ad79dbcad2105b4fe8207a380c37；治理 Draft [#8](https://github.com/easonliu714/event_scraper_public/pull/8) HEAD a9a0839c7cb10aa97a4555ca587473de831174d2。各自 Base 不等於 main。
- P0 SRC-P17／[#267](https://github.com/easonliu714/event_scraper_public/issues/267)：MOC LIST terminal verifier Source/Test 已提交；exact-head [CI 47106898493](https://github.com/easonliu714/event_scraper_public/actions/runs/47106898493) FAIL，job 144255000135 step 5 Clock NameError。不得重做 verifier。
- 唯一 NEXT_ACTION：既有 [OWNER_WORK_ORDER](https://github.com/easonliu714/event_scraper_public/issues/267#issuecomment-7379583774) 優先，依最新 [AGENT_CHECKPOINT](https://github.com/easonliu714/event_scraper_public/issues/267#issuecomment-7378494499) 續作 CI 首因修復→exact-head CI→雙治理同步。最新 Issue/HEAD 漂移須重定位；下游 root/terms、Toolkit，真實 GET/DETAIL 未授權。
- Writer 唯一、每小時 :35 Asia/Taipei，Watchdog 停用；人工與自動分帳。HARD_HOLD_NO_PUBLICATION、舊 TWTC/CKSMH Grant 已消耗，保持 Claim/native_state。

## P30 產品父層（原始 Roadmap crosswalk）
P1～P29 的歷史驗收按原範圍保留；不將舊局部 PASS 擴成新來源或發布 PASS。下列順序描述資料依賴，不要求所有平台一律完成才允許下一平台的安全施工；父項結案與子項開始分開。

| ID | 開始依賴／功能 | DoD／結案邊界 | 原始定位 |
|---|---|---|---|
| P30-L1 | 現有來源、隔離診斷 | 工具及單次診斷證據；非新 FIELD PASS | [Roadmap](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L771-L816) |
| P30-L2 | 來源准入、HTTP | 合法入口、狀態及原始證據 | 同上 |
| P30-L3 | 可合法取得 LIST | 來源清單、穩定 ID、去重、空/異常 HOLD | 同上 |
| P30-L4 | 同 ID LIST 候選 | 詳情／身份證據、跨命名空間隔離 | 同上 |
| P30-L5 | 獨立同 ID DETAIL 證據 | 欄位角色／來源／時間／決策、衝突 HOLD | 同上 |
| P30-L6 | 候選欄位 | 分類、去重、可逆有效性；G5J | 同上 |
| P30-L7 | 來源欄位及品質 | 隔離 JSON／證據／LKG、固定 Golden；R3C-O3 | 同上 |
| P30-L8 | 有獨立品質證據的候選 | 隔離 UI/Android；G5K，保留既有 PASS | 同上 |
| P30-L9 | 獨立發布安全與 Owner 授權 | 正式 JSON、Pages、Android、Rollback；HOLD | 同上 |
| P30-L10 | 整併依賴與獨立授權 | 三 Repo 角色收斂；不得自動刪除 | 同上 |

## 23 個既有 Source Gate（共用流程，不重建 Issue）
| Gate | Source | Issue | 現行 Issue 狀態／範圍 | 原始定位 |
|---|---|---|---|---|
| SRC-P01 | KKTIX | [#251](https://github.com/easonliu714/event_scraper_public/issues/251) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4905) |
| SRC-P02 | ACCUPASS | [#252](https://github.com/easonliu714/event_scraper_public/issues/252) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4906) |
| SRC-P03 | 拓元售票 | [#253](https://github.com/easonliu714/event_scraper_public/issues/253) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4907) |
| SRC-P04 | 寬宏 | [#254](https://github.com/easonliu714/event_scraper_public/issues/254) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4908) |
| SRC-P05 | OPENTIX | [#255](https://github.com/easonliu714/event_scraper_public/issues/255) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4909) |
| SRC-P06 | UDN售票網 | [#256](https://github.com/easonliu714/event_scraper_public/issues/256) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4910) |
| SRC-P07 | FamiTicket | [#257](https://github.com/easonliu714/event_scraper_public/issues/257) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4911) |
| SRC-P08 | 年代售票 | [#258](https://github.com/easonliu714/event_scraper_public/issues/258) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4912) |
| SRC-P09 | TixFun | [#259](https://github.com/easonliu714/event_scraper_public/issues/259) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4913) |
| SRC-P10 | Event Go | [#260](https://github.com/easonliu714/event_scraper_public/issues/260) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4914) |
| SRC-P11 | BeClass | [#261](https://github.com/easonliu714/event_scraper_public/issues/261) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4915) |
| SRC-P12 | ibon | [#262](https://github.com/easonliu714/event_scraper_public/issues/262) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4916) |
| SRC-P13 | 華山1914 | [#263](https://github.com/easonliu714/event_scraper_public/issues/263) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4917) |
| SRC-P14 | 松山文創 | [#264](https://github.com/easonliu714/event_scraper_public/issues/264) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4918) |
| SRC-P15 | KidsClub | [#265](https://github.com/easonliu714/event_scraper_public/issues/265) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4919) |
| SRC-P16 | 台北世貿 TWTC | [#266](https://github.com/easonliu714/event_scraper_public/issues/266) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4920) |
| SRC-P17 | 中正紀念堂 CKSMH | [#267](https://github.com/easonliu714/event_scraper_public/issues/267) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4921) |
| SRC-P18 | iNDIEVOX | [#268](https://github.com/easonliu714/event_scraper_public/issues/268) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4922) |
| SRC-P19 | StrollTimes | [#269](https://github.com/easonliu714/event_scraper_public/issues/269) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4923) |
| SRC-V-TPAC | 臺北表演藝術中心 TPAC | [#250](https://github.com/easonliu714/event_scraper_public/issues/250) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4924) |
| SRC-V-TAINEX | 南港展覽館 TaiNEX | [#270](https://github.com/easonliu714/event_scraper_public/issues/270) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4925) |
| SRC-V-TICC | 台北國際會議中心 TICC | [#271](https://github.com/easonliu714/event_scraper_public/issues/271) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4926) |
| SRC-V-TMC | 台北流行音樂中心 TMC | [#272](https://github.com/easonliu714/event_scraper_public/issues/272) | OPEN（Issue 狀態；產品閉環未採認） | [原列](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4927) |

共用開始條件：來源專屬准入/授權、URL、robots、Claim、budget、時效。依序 LIST→DETAIL/IDENTITY→FIELD→Quality→REVIEW/LKG；獨立 Publisher/正式 Pages/Android 條件達成才可依 Owner 授權結案。Issue open/closed 本身不是驗收證據。其他 22 個來源的最新欄位與子 Gate 狀態須按 Issue/CI 定點讀取；不把歷史 OPEN/SOURCE_READY HOLD 當最新 HTTP 結果。Publisher [#248](https://github.com/easonliu714/event_scraper_public/issues/248) OPEN，無正式啟用授權。詳 [原五步循環](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4929-L4942)。

## 滾動施工索引（最近十筆已記錄事件，非十張新增 Gate）
- [2026-12-01 07:52+08｜SRC-P17 P0 共用場館原生結果持久化（OWNER_DIRECT，非排程成果）](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5287)（歷史原始 scope）
- [2026-12-01 12:25+08｜SRC-P17 P0 場館終端證據獨立離線驗證（OWNER_DIRECT）](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5293)（歷史原始 scope）
- [2026-12-01 19:59+08｜SRC-P17 P0 CKSMH 獨立本機准入入口（OWNER_DIRECT，非排程成果）](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5300)（歷史原始 scope）
- [2026-12-01 22:21+08｜SRC-P17 CKSMH Android local admission USER_ATTESTED_PASS](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5307)（歷史原始 scope）
- [2026-12-01 22:34+08｜SRC-P17 Owner-authorized CKSMH native one-shot grant sealed (OWNER_DIRECT)](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5313)（歷史原始 scope）
- [2026-12-01 22:58+08｜SRC-P17 CKSMH native one-shot reconciliation (OWNER_DIRECT)](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5321)（歷史原始 scope）
- [2026-12-01｜Owner-approved all-platform source strategy / SRC-P17 P0 alternative source foundation (OWNER_DIRECT)](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5328)（歷史原始 scope）
- [2026-12-02 19:10+08｜SRC-P17 MOC same-UID LIST/DETAIL integration (OWNER_DIRECT)](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5336)（歷史原始 scope）
- [2026-12-02｜SRC-P17 independently pinned MOC LIST native executor (OWNER_DIRECT)](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5344)（歷史原始 scope）
- [2026-12-03 Asia/Taipei — SRC-P17 MOC conservative robots preflight (P0, OWNER_DIRECT)](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5353)（歷史原始 scope）

## 保護及結案
HTTP/LIST/DETAIL/IDENTITY/FIELD/GOLDEN/PUBLICATION 分層；CI/mock 不代替 native。保留 Android CKSMH/TWTC USER_ATTESTED_PASS 及 L8 已驗範圍，保留 Golden、正式資料、失敗及 consumed grant。Owner 最新來源政策 2026-12-01：新 scope robots404 REVIEW，非自動 GET；舊授權不回溯。401/403/429 STOP；5xx/timeout/redirect HOLD。正式 main、Merge、Publisher、Scheduler、Notifier、Golden/正式 JSON、Release/Deploy 不得自行變更。
- [完整歷史 Roadmap](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md)；[原權威與歷史 Roadmap](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L904-L1147)。
- [原始新來源政策及最近證據](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5271-L5360)。
- [全章節定位與原始 pins](https://github.com/easonliu714/event_scraper_public/blob/384cca98c82643805601c18f8e4ec29a75668d06/governance/archive/EVENTRADAR_CANONICAL_LOCATOR_a9a0839.json)，只按 key/range 讀，不是新權威。
- 對應架構同路徑 `docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md`。切換前補全部現行子 Gate 語義、closure/依賴 DAG、讀取器相容性驗證及 Owner 授權；候選本身不得作為施工或發布准入。
