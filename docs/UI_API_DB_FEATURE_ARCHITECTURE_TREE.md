# 活動暨售票雷達｜UI／API／資料儲存／CI 功能架構樹（GOV-02 候選）

> GOV-02 精簡候選，僅獨立遷移分支，未切換權威；現行 PR #8 及最新 Owner/GitHub 證據仍有效。以下為現行導航的第一版，不是所有歷史子 Gate 的語義驗收。原始文件完整保留於 a9a0839c7cb10aa97a4555ca587473de831174d2，所有歷史 PASS、HOLD、撤銷、已消耗 Attempt 依原始 scope。未映射狀態 UNKNOWN，禁止用候選重新授權或重做。

## 共用現行交易
只讀同分支 Roadmap 的 CURRENT；實際施工仍以現行治理 #8、Issue #267 與 GitHub exact-head 證據為準。不得維護第二個 NEXT_ACTION。

## 產品目標架構
```text
官方 Open API / JSON / RSS / 場館官網（售票與報名補充）
  → 來源專屬准入/Claim/限速/robots
  → scraper.py 多來源入口（既有；禁止直接觸發舊副作用）
  → 固定 Adapter LIST → 同 ID DETAIL → FIELD
  → 共用 Core：身份/來源/時效/欄位角色/去重/分類/品質
  → 隔離 REVIEW/HOLD → Candidate CAS / LKG / Diff / Rollback
  → 獨立授權 Publisher（HOLD） → docs/data.json → 正式 PWA
工程狀態旁路 docs/platform_status.json → PWA 獨立面板
```

## 功能、API、資料與測試定位
| 層 | 功能及實際 Source／原始定位 | 驗收邊界 |
|---|---|---|
| UI/UX | 正式 `docs/index.html`、manifest、活動列表/搜尋/分類/篩選/詳情、日期/地點/票價/摘要/圖片/官方連結；[原 UI 樹](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1529-L1581) | 保留既有 Android PASS；新資料/欄位分別驗收 |
| HTTP/API | [原內外部 API/HTTP 樹](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1582-L1626)；官方來源優先、歷史 ShowNews /test-crawl 具副作用 | 官方 GET 須逐來源授權；不得觸發舊通知 |
| Adapter/Core | [原 Python 解析/呼叫鏈](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1627-L1682)、[共用契約](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L6220-L6240)；`scripts/p30_offline_source_adapters.py`、`scripts/p30_tpac_multi_event_refresh.py` | 同 ID 與欄位角色各自驗收；原始 archive 不當新 GET |
| Storage | [原資料保存架構](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1683-L1746)、[JSON schema](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1729-L1746)；靜態 JSON＋隔離 Candidate CAS/LKG | 不預設自建 DB/API；正式資料不破壞；SQLite/API 須獨立需求 |
| UI↔來源 | [原關聯矩陣](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1747-L1769)；[P30 新資料契約](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1313-L1388) | 不以工程狀態當活動資料 |
| Field | value/role/event_id/source_url/observed_at/decision/hold_reason；日期、活動/售票、一般票價/優惠、場地/廳別/地址、海報/座位圖區分 | 缺證據 UNKNOWN，矛盾 REVIEW/HOLD，Golden 固定回歸 |
| CI/實機 | `tests/p30/test_p30_offline_source_adapters.py`；工程 Draft #243；[歷史證據級別](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1523-L1528) | exact-head Job/Artifact/Android 分層；未驗不可 PASS |
| Publisher | [原架構發布節點](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1361-L1388)，Issue #248 | HARD_HOLD_NO_PUBLICATION |
| Repo 依賴 | Source 正式唯一 PWA；Preview/ShowNews 歷史相容與整併 | 不刪除，不自行部署 |

## MOC 當前接點
`run_moc_list_native_once()` → sealed pending/http/response/completed_at/raw/review/result → `verify_moc_list_terminal_receipt()`／`--moc-terminal-root`：offline integrity REVIEW 已 ENGINEERING_PASS，不能認證裝置或真實遠端 Claim；[CI 47140652888](https://github.com/easonliu714/event_scraper_public/actions/runs/47140652888)、[現行原文](https://github.com/easonliu714/event_scraper_public/blob/ded0aae5dd3c401bdef77b108e7184baefb9b3c5/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10146-L10154)。
新 `collect_moc_list_local_admission()`／`--moc-local-admission-root`：只讀獨立 checkout HEAD/Source/Test pin、MOC 專屬 private empty root dev/ino、獨立 terms bytes SHA256；不核准 terms/404、不產生 grant/claim、不寫 root、不 GET/DETAIL/CAS/publish。Source/Test 已提交且 CI 47234639683 SUCCESS（38 adapter tests、31 steps），closure 7396615574；以 Roadmap CURRENT 為唯一動態交易入口。下游 Toolkit/Owner approval/native LIST/DETAIL/Field/LKG 分別驗收。

## TPAC / TWTC 功能與資料流對照（局部已核實）
- TPAC：雙 catalog → 原始 LIST/同 ID DETAIL → archived inventory/field ledger → shared Candidate CAS → 固定 PWA REVIEW projection。歷史 38 IDs／3 DETAIL REVIEW／35 HOLD；3 筆投影、venue/price/period/showtimes 僅歷史 REVIEW；source_current=False。CI 45642285965、45915146036、46114440343、45986438607；[原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5167-L5173)、[欄位及投影](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5210-L5230)。#245 UI scope 獨立，#246/#248 發布仍 HOLD。
- TWTC：`_twtc_list/_twtc_period_fields` → same-ID/date role → shared CAS。舊39 Android PASS 不代表新原始資料；20+3 synthetic regression CI 45645745818。獨立本機 admission → one-shot Claim → robots404 HOLD → pin retirement；保留原 consumed grant/Claim/state，不自動重試。CI 46426760938，[原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5271-L5284)。
- MOC Toolkit `toolkits/p0_moc_list_local_admission_v100/`：ZIP 已封裝；Owner 精確三檔白名單修補，CI 47335886080 SUCCESS；其他 Workflow bytes 相同，原始 pinned checkout Linux wrapper CI 47455808675 SUCCESS；Android 未驗。原 admission ENGINEERING_PASS 仍有效；native Terms/GET/Claim 不授權。

## KKTIX / ACCUPASS Adapter／Candidate 路徑（局部證據映射）
- 共用 `scripts/p30_offline_source_adapters.py`：LIST → 同 ID DETAIL → FIELD REVIEW/HOLD → Candidate CAS/LKG → rollback；分離 provider identity，listed DETAIL 缺件保留舊資料，健康 sibling 不受影響。歷史 CI 45198918886/45199636994/45202508283；[原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5083-L5105)。
- ACCUPASS：exact URL/UTM receipt → independent provider CLI → sealed partition union → persistent inventory/backlog → fair attempts → archive locator fixed batch。CI 45316849537/45390291453/45398731504/45516044929/45544989347/45622169287；[原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5114-L5165)。全部工程證據仍非官方新來源/全台 coverage/正式 FIELD，未授權擷取或發布。
- 本輪 MOC Toolkit exact CI 47335886080 與封裝驗收邊界：[現行增量](https://github.com/easonliu714/event_scraper_public/blob/235d9605759a0c6f87969667d93ef1263c6bb99a/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10163-L10170)；不重做前置 admission。

## OPENTIX Adapter／Receipt／Publisher REVIEW 路徑（局部固定 Source crosswalk）
- Native exact `/event/2070446724700692480`：[`exact_href`／`EventLocal`／`inspect_pair`／`explicit_robots_allow`／`run_line_once`](https://github.com/easonliu714/event_scraper_public/blob/fa84f9b819bd4be91463d74c96e0aca4447e99d1/scripts/p30_ab_opentix_ticc_native_once.py#L49-L179)，blob 6302de4c105a79ffcffd01de284666bb94334b57；歷史 CI 42384342638，一次性已消耗，raw HTML 未保存，非現時 FIELD。
- Caller bridge：[`build_review_envelope`／`_validate_snapshot`](https://github.com/easonliu714/event_scraper_public/blob/de40a27e4909d0faaeb015d2ea34b3e21c17df4f/scripts/p30_review_bridge.py#L51-L185)，blob 608aad1cbdbc9f87a0e7957c625d6d551fc44a20；A_OPENTIX 維持 CALLER_SUPPLIED_NOT_NATIVE，非 native body。
- Sealed receipt：[`audit_opentix_native_sealed_archive`／`persist_opentix_2070_receipt_lkg`](https://github.com/easonliu714/event_scraper_public/blob/0ad57226c58a1c154cb9c79bd1fa63544e1420f3/scripts/p30_source_stream_gate.py#L1576-L1693)，blob e29fb19618908263015ade3254c56244d87e4763；CI 42436553885，receipt-only LKG=1、Body LKG=0，不具新鮮度或獨立 FIELD。
- Publisher isolated dryrun：[`identity`／`verified_shape`／`review_bridge_only`／`plan`](https://github.com/easonliu714/event_scraper_public/blob/7a21da8ffb0945caa4e1e51cc50fdabc66987ff1/scripts/p30_daily_publisher_dryrun.py#L20-L143)，blob 7a3c0c3a5b7a8d89dac21e98a22507b1400f393c；CI 42746614582，A_OPENTIX REVIEW envelope 與 shape_valid/would_add 分離。正式資料、UI/API/Schema 未變，完整 reader compatibility 尚未驗。#255 仍 OPEN；HARD_HOLD_NO_PUBLICATION。

## Reader／Schema 實證（固定 ref，2026-12-05）
工具端讀完整文本，僅回傳 path/blob/bytes/指定 literal hits；掃描 `ROADMAP_PR_ISSUE_CLOSURE_AUDIT`、`UI_API_DB_FEATURE_ARCHITECTURE_TREE`、`governance/archive`。非動態解析／全 repo 完整搜尋，不宣稱所有 reader 相容。

| 固定範圍 | 版本數 | 具體讀取器／結果 |
|---|---:|---|
| [#243 HEAD](https://github.com/easonliu714/event_scraper_public/commit/4f8dce726b961a2ae1d732e502acc98d4b83e2f2) | 24 | PR 全部 changed files（1 workflow、10 scripts、10 tests、3 Toolkit members），零指定 literal hits；包含原始 Toolkit／新 integration test |
| [#245 HEAD](https://github.com/easonliu714/event_scraper_public/commit/c3dbe401fa16c461986188a038df596ada443c45) | 4 | 全部 changed files（2 workflows、index、JS test），零 hits |
| [#246 HEAD](https://github.com/easonliu714/event_scraper_public/commit/47d2ebae810eb1a69989c59d085c3c74d6fde26c) | 3 | workflow、publisher dryrun、test；`verified_shape/review_bridge_only/plan`，零 hits |
| [main](https://github.com/easonliu714/event_scraper_public/commit/4d207948526cd6a6e8ecd79ecd1251dcf44b31e8) | 5 | `docs/index.html`、`docs/platform-status.html`、`docs/data.json`、`docs/platform_status.json`、`scraper.py`；僅 status JSON 兩個 canonical 路徑 literal |
 
- 正式 PWA `docs/index.html` L487 fetch data.json；`docs/platform-status.html` L147 fetch platform_status.json。status JSON L12-13 `sourceAuthority.governanceDocuments` 是 metadata 路徑，`governanceBranch` 指向現行 #8 branch。兩路徑和 branch 保留；不變更正式 status，不把現行治理 Draft 切換成 main。
- 正式 `docs/data.json` blob 342eb7c101115b05dbc6ff90de7bd97d5bd63d59：array、1 筆，觀測 16 keys：`date`、`description`、`formal_field_pass`、`golden_accepted`、`img_url`、`location`、`platform`、`price`、`published`、`scraped_at`、`source_event_id`、`title`、`type`、`url`、`_formal_field_evidence`、`_publication`。歷史 exporter [契約](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1729-L1746) 13 keys，與觀測交集 10；歷史欄位未出現在這筆正式 snapshot：region, ticket_date, detail_checked_at；現行額外欄位：formal_field_pass, golden_accepted, published, source_event_id, _formal_field_evidence, _publication。這是 schema 觀測，不是完整 schema required/optional 驗收或欄位真值；不得用歷史 schema 刪現行欄位。
- 正式 `docs/platform_status.json` blob 720cac528faacc9560a5ab41ce725bf8cc183166：object 12 top-level keys（kind, schemaVersion, reportDate, timezone, scope, sourceAuthority, baselineSummary, separateEvidence, production, platforms, glossary, latestEngineering）；platforms 19 rows，第一筆 7 keys（id, platform, baseline, phase, blocker, stages, independentGate）。正式活動及工程狀態維持分離；未修改其值。
- MOC 原始 Toolkit wrapper 實測 [CI 47455808675](https://github.com/easonliu714/event_scraper_public/actions/runs/47455808675)、[現行增量](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10171-L10177)，Linux 真實 Git/原始 pin+合成 Terms PASS；Android/native 權威 HOLD，非官方新 GET。
- 限制：36 個 ref/path 版本的 literal scan 不是完整活躍 reader 集合；未掃描未列於 changed files 的其他 workflows/歷史工具/Preview/ShowNews 全樹，動態或內容依賴也未證完。未完成全域語義、UI/API/Schema 逐項驗收及 switch authority 前不得切換。

## 原始證據索引與候選限制
完整 [Architecture 歷史原文](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md)， [P24 功能樹](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1444-L1804)，[全章節 locator](https://github.com/easonliu714/event_scraper_public/blob/384cca98c82643805601c18f8e4ec29a75668d06/governance/archive/EVENTRADAR_CANONICAL_LOCATOR_a9a0839.json)。
本候選未完成所有歷史細項 API/Schema/Source/Test 語義映射與實際活躍 reader 相容性證明。保留原文與 pins；未經完成 DoD 及獨立 Owner 明示授權不可替換 PR #8 或 main。產品施工不阻斷。

- 本輪新增准入工程結案定位（不取代歷史原文）：[現行增量](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10155-L10162)。
