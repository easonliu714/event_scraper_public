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
- MOC Toolkit `toolkits/p0_moc_list_local_admission_v100/`：ZIP 已封裝；Owner 精確三檔白名單修補，CI 47335886080 SUCCESS；其他 Workflow bytes 相同，實際 pinned checkout wrapper/Android 未驗。原 admission ENGINEERING_PASS 仍有效；native Terms/GET/Claim 不授權。

## KKTIX / ACCUPASS Adapter／Candidate 路徑（局部證據映射）
- 共用 `scripts/p30_offline_source_adapters.py`：LIST → 同 ID DETAIL → FIELD REVIEW/HOLD → Candidate CAS/LKG → rollback；分離 provider identity，listed DETAIL 缺件保留舊資料，健康 sibling 不受影響。歷史 CI 45198918886/45199636994/45202508283；[原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5083-L5105)。
- ACCUPASS：exact URL/UTM receipt → independent provider CLI → sealed partition union → persistent inventory/backlog → fair attempts → archive locator fixed batch。CI 45316849537/45390291453/45398731504/45516044929/45544989347/45622169287；[原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5114-L5165)。全部工程證據仍非官方新來源/全台 coverage/正式 FIELD，未授權擷取或發布。
- 本輪 MOC Toolkit exact CI 47335886080 與封裝驗收邊界：[現行增量](https://github.com/easonliu714/event_scraper_public/blob/235d9605759a0c6f87969667d93ef1263c6bb99a/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10163-L10170)；不重做前置 admission。

## 原始證據索引與候選限制
完整 [Architecture 歷史原文](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md)， [P24 功能樹](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1444-L1804)，[全章節 locator](https://github.com/easonliu714/event_scraper_public/blob/384cca98c82643805601c18f8e4ec29a75668d06/governance/archive/EVENTRADAR_CANONICAL_LOCATOR_a9a0839.json)。
本候選未完成所有歷史細項 API/Schema/Source/Test 語義映射與實際活躍 reader 相容性證明。保留原文與 pins；未經完成 DoD 及獨立 Owner 明示授權不可替換 PR #8 或 main。產品施工不阻斷。

- 本輪新增准入工程結案定位（不取代歷史原文）：[現行增量](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10155-L10162)。
