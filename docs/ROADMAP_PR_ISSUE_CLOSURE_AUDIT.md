# 活動暨售票雷達｜Roadmap、PR、Issue 稽核（GOV-02 候選）

> GOV-02 精簡候選，僅獨立遷移分支，未切換權威；現行 PR #8 及最新 Owner/GitHub 證據仍有效。以下為現行導航的第一版，不是所有歷史子 Gate 的語義驗收。原始文件完整保留於 a9a0839c7cb10aa97a4555ca587473de831174d2，所有歷史 PASS、HOLD、撤銷、已消耗 Attempt 依原始 scope。未映射狀態 UNKNOWN，禁止用候選重新授權或重做。

## CURRENT（唯一交易入口，切換前須重新定位）
- Source main 4d207948526cd6a6e8ecd79ecd1251dcf44b31e8；歷史協作 main：Preview 03e515d65e827d5ed67fe341d079907a96bf784a；ShowNews 85fed3e85ff5deff479a85b8d692aa9e6d2bdcad。
- 工程 Draft [#243](https://github.com/easonliu714/event_scraper_public/pull/243) HEAD 4f8dce726b961a2ae1d732e502acc98d4b83e2f2；治理 Draft [#8](https://github.com/easonliu714/event_scraper_public/pull/8) HEAD 2f032ef5df3cab84d38b006b5be14f5b1df88e6e。各自 Base 不等於 main。
- P0 SRC-P17／[#267](https://github.com/easonliu714/event_scraper_public/issues/267)：terminal verifier/Clock 修復已 ENGINEERING_PASS（HEAD d651cd8ff61a4a99e45a2ed132e0b3a280e2e755，[CI 47140652888](https://github.com/easonliu714/event_scraper_public/actions/runs/47140652888)，[closure](https://github.com/easonliu714/event_scraper_public/issues/267#issuecomment-7383530319)，[原治理增量](https://github.com/easonliu714/event_scraper_public/blob/ded0aae5dd3c401bdef77b108e7184baefb9b3c5/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5361-L5369)）。不重做。
- 唯一 NEXT_ACTION：#267 MOC 原始 Toolkit 固定 checkout Linux wrapper 已 ENGINEERING_PASS（[CI 47455808675](https://github.com/easonliu714/event_scraper_public/actions/runs/47455808675)，[現行增量](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5386-L5392)）；Android no-GET admission／獨立 Terms 仍 HOLD，無新 GET/Claim/pin 授權。當前可施工工單 #273：完成其餘來源語義與未掃描活躍 reader，勿重做已完成工作。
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

## SRC-P17 當前子任務語義 crosswalk（定位別名，不新增 Gate／Issue）
所有子項屬 #267；父項開始與結案分離。依賴僅此鏈，不表示全部來源須等候；歷史 PASS scope 不擴張。資料已核對 #8 最新增量；別名不是歷史原始 Gate ID。

| 工作節點 | 父項 | 直接開始依賴 | 狀態 | DoD／Closure locator | HOLD／限制 |
|---|---|---|---|---|---|
| MOC-ROBOTS | SRC-P17 | 既有授權與前置證據 | ENGINEERING_PASS | CI 47001409171; checkpoint 7362988976 | native scope not granted |
| MOC-TERMINAL | SRC-P17 | MOC-ROBOTS | ENGINEERING_PASS | CI 47140652888; checkpoint 7383530319 | native authentication/remote Claim not established |
| MOC-ADMISSION | SRC-P17 | MOC-TERMINAL | ENGINEERING_PASS | CI 47234639683; checkpoint 7396615574 | terms approval and native authorization absent |
| MOC-TOOLKIT | SRC-P17 | MOC-ADMISSION | LINUX_WRAPPER_PASS_DEVICE_HOLD | sealed executable offline Toolkit, independent readback | no native GET |
| MOC-LIST-NATIVE | SRC-P17 | MOC-TOOLKIT | HOLD | new owner grant, real device and independent receipt verification | independent scope, terms, claim and grant |
| MOC-DETAIL-FIELD | SRC-P17 | MOC-LIST-NATIVE | HOLD | same UID DETAIL and field evidence; independent scope | current DETAIL OAS/auth UNKNOWN |
| MOC-REVIEW-LKG | SRC-P17 | MOC-DETAIL-FIELD | OPEN | accepted field provenance and isolated LKG/CAS regression | not publication |

- 依賴檢查：7 個唯一節點、6 條直接依賴、無循環、無缺失引用（僅此當前鏈）。
- NEVER_RERUN：已驗收 robots、terminal verifier/Clock 原 scope；舊 TWTC/CKSMH grant 永久消耗，保留 Claim/native_state。不得將新本機 evidence 當 Owner terms approval 或 source GET。
- 來源原文：[現行增量](https://github.com/easonliu714/event_scraper_public/blob/ded0aae5dd3c401bdef77b108e7184baefb9b3c5/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5361-L5369)；[架構增量](https://github.com/easonliu714/event_scraper_public/blob/ded0aae5dd3c401bdef77b108e7184baefb9b3c5/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10146-L10154)。舊 archive pins 不變。
- 其餘來源最新子 Gate/Closure、完整 UI/API/JSON Schema 與活躍 reader 仍未全量語義核驗；GOV-02 HOLD，禁止切換。

## TPAC / TWTC 當前重要語義 crosswalk（既有 Gate 的定位別名）
#250、#266 已核對仍 OPEN；以下只映射已具證據的關鍵節點，不宣稱所有子 Gate 已完成映射。依賴為此工作鏈的資料/施工關係，非父 Gate 結案前置；歷史 scope 不擴張。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| TPAC-ARCHIVE-IDENTITY | SRC-V-TPAC | 既有前置及安全准入 | ARCHIVED_EVIDENCE_ONLY | #250 / 2 LIST, 38 IDs, 3 DETAIL; 35 HOLD [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5167-L5173) | no new GET; no namespace mixing |
| TPAC-SHARED-CAS | SRC-V-TPAC | TPAC-ARCHIVE-IDENTITY | ENGINEERING_PASS | CI 45642285965 / real archived 38 identities [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5167-L5173) | no live source_current/accepted FIELD |
| TPAC-FIELD-REVIEW | SRC-V-TPAC | TPAC-SHARED-CAS | ENGINEERING_PASS_REVIEW_ONLY | CI 45915146036, 46114440343; venue/price/period/showtimes [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5210-L5230) | historical bytes only; screenshot drift needs new evidence |
| TPAC-PWA-PROJECTION | SRC-V-TPAC | TPAC-FIELD-REVIEW | ENGINEERING_PASS_REVIEW_ONLY | CI 45986438607; fixed 3 archived IDs; #245 UI CI separately [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5217-L5223) | no production Android/new data PASS |
| TPAC-NATIVE-RENEWAL | SRC-V-TPAC | 既有前置及安全准入 | HOLD | #250 source-specific scope/6h Claim retention + fresh authorization [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5167-L5173) | no reuse consumed grants/rolling authority |
| TPAC-PUBLISH | SRC-V-TPAC | TPAC-NATIVE-RENEWAL, TPAC-PWA-PROJECTION | HOLD | independent accepted same-ID fields, #246/#248 release gate [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5167-L5173) | HARD_HOLD_NO_PUBLICATION |
| TWTC-ADAPTER | SRC-P16 | 既有前置及安全准入 | ENGINEERING_PASS | CI 45645745818 / variable 20+3 fixture and same-ID period [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5176-L5182) | historical 39 Android PASS not live |
| TWTC-LOCAL-ADMISSION | SRC-P16 | TWTC-ADAPTER | USER_ATTESTED_PASS_LOCAL_ONLY | CI 46424623542; local root proof [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5271-L5276) | old grant exclusively scoped, not reusable |
| TWTC-ONCE | SRC-P16 | TWTC-LOCAL-ADMISSION | HTTP_RESPONSE_ONLY_HOLD | robots404; Claim readback; consumed grant SHA 55828f998c5aed3d47b9fa8a6b657ec688a424054ebf2c7cae1711f428bd5cc1 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5278-L5284) | NEVER_RERUN V100, preserve Claim/state |
| TWTC-RETIRE | SRC-P16 | TWTC-ONCE | ENGINEERING_PASS | CI 46426760938 / pin retired, non200 body not read [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5278-L5284) | old grant remains consumed |
| TWTC-NEW-SCOPE | SRC-P16 | TWTC-RETIRE | HOLD | new independent terms/robots assessment + Owner grant [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5278-L5284) | not automatic retry; no new GET |
| TWTC-FIELD-PUBLISH | SRC-P16 | TWTC-NEW-SCOPE | HOLD | same-ID DETAIL / independent FIELD, LKG, separate publication [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5176-L5182) | #266 remains OPEN |

局部 DAG 驗證：12 unique nodes / 10 direct edges / acyclic / all references resolve。TPAC 其他 historical subgate、跨主機 rolling Claim、其餘 Source、完整 UI/API/JSON Schema、活躍 reader 仍須按 scope 定點核驗。不得將舊 issue closed 或歷史工程 PASS 當現行 source_ready。

## KKTIX / ACCUPASS 當前關鍵語義 crosswalk（定位別名，不新增 Gate）
#251、#252 仍 OPEN；隔離工程 PASS 不等於官方來源 E2E 或正式 FIELD。以下為具歷史證據的工作鏈，完整全域依賴與 reader 仍 HOLD。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| KKTIX-ADAPTER | SRC-P01 | 既有前置及安全准入 | ENGINEERING_PASS_SYNTHETIC | 45198918886 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5083-L5089) | historical 403; no retry |
| KKTIX-CAS | SRC-P01 | KKTIX-ADAPTER | ENGINEERING_PASS_SYNTHETIC | 45199636994 / 45202508283 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5090-L5105) | retain sibling and listed DETAIL HOLD |
| KKTIX-NATIVE-FIELD | SRC-P01 | KKTIX-CAS | HOLD | lawful raw pair and independent FIELD [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5106-L5113) | no new GET without scope |
| ACCU-ADAPTER | SRC-P02 | 既有前置及安全准入 | ENGINEERING_PASS_SYNTHETIC | 45198918886 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5083-L5089) | no source-ready inference |
| ACCU-CAS | SRC-P02 | ACCU-ADAPTER | ENGINEERING_PASS_SYNTHETIC | 45199636994 / 45202508283 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5090-L5105) | non-destructive CAS/rollback |
| ACCU-URL | SRC-P02 | ACCU-CAS | ENGINEERING_PASS | 45316849537 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5114-L5122) | exact UTM/receipt rules, not live |
| ACCU-INDEPENDENT-CLI | SRC-P02 | ACCU-URL | ENGINEERING_PASS | 45390291453 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5123-L5132) | no synthetic sibling required |
| ACCU-PARTITION-UNION | SRC-P02 | ACCU-INDEPENDENT-CLI | ENGINEERING_PASS_SYNTHETIC | 45398731504 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5133-L5141) | no nationwide coverage claim |
| ACCU-BACKLOG | SRC-P02 | ACCU-PARTITION-UNION | ENGINEERING_PASS_SYNTHETIC | 45516044929 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5142-L5150) | restart-safe inventory |
| ACCU-FAIR-RETRY | SRC-P02 | ACCU-BACKLOG | ENGINEERING_PASS_SYNTHETIC | 45544989347 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5151-L5158) | no starvation, not native retry authority |
| ACCU-SEALED-BATCH | SRC-P02 | ACCU-FAIR-RETRY | ENGINEERING_PASS_SYNTHETIC | 45622169287 [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5159-L5165) | archive locator, do not redo |
| ACCU-NATIVE-FIELD | SRC-P02 | ACCU-SEALED-BATCH | HOLD | lawful complete raw pair, independent FIELD [原文](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5159-L5165) | coverage UNKNOWN, no new GET/POST |

局部 DAG：12 unique nodes / 10 direct edges / acyclic / all references resolve。已驗收 adapter/CAS/partition/backlog/fair retry/archive locator 不重做；沒有合法 raw bytes 不宣稱 LIVE，來源與發布授權獨立。

## OPENTIX 關鍵語義 crosswalk（定位別名，不新增 Gate）
#255 OPEN；父項 SRC-P05 的產品結案仍 HOLD。歷史實際 native event 2070446724700692480 與 rendered、caller fixture、receipt-only LKG 分層；不擴張證據。下列為局部直接開始依賴，不等於父 Gate 結案。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| OPENTIX-NATIVE-2070 | SRC-P05 | 既有前置及安全准入 | HISTORICAL_NATIVE_REVIEW | CI 42384342638 / Artifact 13578708475; 1 same-ID LIST/DETAIL, title REVIEW [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4148-L4154) | raw HTML not retained; consumed one-shot NEVER_RERUN |
| OPENTIX-REVIEW-BRIDGE | SRC-P05 | OPENTIX-NATIVE-2070 | ENGINEERING_PASS_CALLER_ONLY | CI 42389202379; source-bound A_OPENTIX [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4156-L4166) | caller bytes not native; accepted FIELD=0 |
| OPENTIX-RECEIPT-LKG | SRC-P05 | OPENTIX-NATIVE-2070 | ENGINEERING_PASS_RECEIPT_ONLY | CI 42436553885 / Artifact 13598854175; receipt LKG=1, body=0 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4280-L4288) | sealed-time only; no replay consumed GET |
| OPENTIX-RENDERED-AUTHORITY | SRC-P05 | OPENTIX-NATIVE-2070 | HISTORICAL_RENDERED_REVIEW | same event 2070446724700692480 title/organizer/hall; CI 42477808432 engineering separate [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4384-L4392) | no raw SHA/native/new FIELD; no Session inference |
| OPENTIX-DRYRUN | SRC-P05 | OPENTIX-REVIEW-BRIDGE | ENGINEERING_PASS_REVIEW_ONLY | PR #246 CI 42746614582 17/17; review_bridge_only [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4653-L4660) | no would_add or formal publication; first failure CI 42746580130 preserved |
| OPENTIX-NATIVE-FIELD | SRC-P05 | OPENTIX-RECEIPT-LKG, OPENTIX-RENDERED-AUTHORITY | HOLD | new independently authorized lawful raw pair and exact field authority [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4280-L4288) | no fresh GET without scope; no body invented |
| OPENTIX-PUBLISH | SRC-P05 | OPENTIX-NATIVE-FIELD, OPENTIX-DRYRUN | HOLD | independent LKG/CAS/rollback, Golden, Owner release, Pages/Android [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4653-L4660) | HARD_HOLD_NO_PUBLICATION; #255 remains OPEN |

局部 DAG：7 unique nodes / 8 direct edges / acyclic / all references resolve；duplicate、cycle、missing reference 三項負測試拒絕。#255 [原始 DoD](https://github.com/easonliu714/event_scraper_public/issues/255) 要求可重複多活動 LIST→DETAIL→FIELD、LKG/CAS/rollback 與獨立正式發布驗收；此局部 crosswalk 不代表完成。原始歷史與失敗保留；不重做已消耗 OPENTIX one-shot、receipt-only persistence 或已驗 dryrun。

## ibon 關鍵語義 crosswalk（既有 Gate 定位別名，不新增 Issue）
#262 / SRC-P12 OPEN；以下依歷史原文區分工程診斷、來源觀測、身份矛盾與正式結案。直接依賴表示此局部 evidence/施工關係，非全域 DAG 或所有歷史 PR base。獨立事件 39946、40030、39961 不互相當作前置；不得以其中一筆 REVIEW 消除另一筆矛盾。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| IBON-D | SRC-P12 | 既有前置及安全准入 | HISTORICAL_HTTP_DIAGNOSTIC | 40447833667; 2 HTTP200 shells, 0 IDs [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L385-L394) | no detail attempted; no empty inventory inference |
| IBON-E | SRC-P12 | IBON-D | HISTORICAL_RENDERED_LIST | 40449476633 / artifact 12709568132; 22 bounded rendered IDs [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L375-L383) | not current inventory or full coverage |
| IBON-F | SRC-P12 | IBON-E | HISTORICAL_TITLE_REVIEW | 40494326021 / artifact 12729277485; 5 sampled IDs [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L367-L376) | no FIELD; historical 5/5 only |
| IBON-G | SRC-P12 | IBON-F | HISTORICAL_FIELD_DIAGNOSTIC | 40511115223 / artifact 12738140163; 5 REJECT_MISSING_DATE_TIME [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L359-L367) | no date from sibling or whole page |
| IBON-H | SRC-P12 | IBON-F, IBON-G | HISTORICAL_IDENTITY_CONFLICT | 40516301527 / artifact 12740505389; 4/5, 39961 HOLD_TITLE_MISMATCH [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L329-L338) | preserve mismatch and cancelled/failed runs |
| IBON-I | SRC-P12 | IBON-F, IBON-H | HISTORICAL_CURRENT_PARITY_REVIEW | 40524765567 / artifact 12744025880 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L319-L326) | historical mismatch not resolved |
| IBON-J | SRC-P12 | IBON-I, IBON-H | HISTORICAL_REPEATABILITY_REVIEW | 40619619643 / artifact 12786507149; 2/2 within one run [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L308-L316) | not long-term certification |
| IBON-K | SRC-P12 | IBON-J, IBON-H | HISTORICAL_CROSS_WINDOW_REVIEW | 40673236521 / artifact 12809656497; 3/3 two windows [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L297-L305) | not permanent identity PASS; NEVER_RERUN bounded audit |
| IBON-L | SRC-P12 | IBON-F | HISTORICAL_FIELD_HOLD | 40681114004 / artifact 12812317856; 4/4 title, 0 review pairs [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L288-L294) | no inferred dates or prices |
| IBON-M | SRC-P12 | IBON-L | HISTORICAL_FIELD_HOLD | 40682420113 / artifact 12813381760; 4/4 title, ambiguous neighbor [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L278-L285) | 0 field |
| IBON-N | SRC-P12 | IBON-M, IBON-F | HISTORICAL_FIELD_HOLD | 40686039228 / artifact 12814702732; 39575 mismatch, 3/4 title [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L269-L275) | 0 direct EVENT_PERIOD; preserve earlier scope |
| IBON-O | SRC-P12 | IBON-N, IBON-F | HISTORICAL_TOPOLOGY_HOLD | 40702378377 / artifact 12820574944; 4/4 interactive local [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L262-L266) | H3-only cause not proved |
| IBON-P | SRC-P12 | IBON-O, IBON-F | HISTORICAL_INTERACTION_DIAGNOSTIC | 40711541169 / artifact 12826851317; 36 tests [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L253-L260) | no click/field promotion |
| IBON-Q | SRC-P12 | IBON-P, IBON-F | HISTORICAL_HYDRATION_HOLD | 40721117824 / artifact 12829898767; 39878 passive [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L243-L249) | no identity certification |
| IBON-R | SRC-P12 | IBON-Q, IBON-F | HISTORICAL_HEADING_REVIEW | 40731815454 / artifact 12835237400; 36 tests [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L234-L239) | absence vs mismatch distinguished; preserve prior HOLD |
| IBON-S | SRC-P12 | IBON-R, IBON-F | HISTORICAL_TITLE_READINESS | 40740745592 / artifact 12838189367; 39907 complete-state nonmatch [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L225-L231) | document complete not title ready |
| IBON-T | SRC-P12 | IBON-S, IBON-F | HISTORICAL_HEADING_ABSENCE_HOLD | 40749692079 / artifact 12842508760; 39907 transient absence [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L216-L222) | no inferred wrong-event title; first CI FAIL preserved |
| IBON-U | SRC-P12 | IBON-K, IBON-H | HISTORICAL_CURRENT_H1H2_REVIEW | 40759836065 / artifact 12846208917; 46 tests [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L207-L213) | 39961 historical conflict OPEN; do not repeat short-window probe |
| IBON-ZEPP-39946 | SRC-P12 | 既有前置及安全准入 | ENGINEERING_PASS_CROSS_SOURCE_REVIEW | PR #214 / CI 41339576641 6/6; rid160667 → ticket39946 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2507-L2508) | ticket title/session/checkout unknown; 3200=3180+20 benefit |
| IBON-INDEX-40030 | SRC-P12 | 既有前置及安全准入 | INDEXED_DISCOVERY_ONLY | 40030 indexed public detail; no native probe consumed in original scope [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4209-L4220) | no LIST edge/robots allowance or accepted FIELD |
| IBON-NEW-SCOPE | SRC-P12 | 既有前置及安全准入 | HOLD | new source-specific terms/robots/claim/budget and Owner grant [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4906-L4916) | no new GET; no historical authority reuse |
| IBON-NATIVE-FIELD | SRC-P12 | IBON-NEW-SCOPE | HOLD | lawful repeatable LIST→same-ID DETAIL→independent typed field; resolve event-specific conflict [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L207-L213) | prior REVIEW not promotion; exact event namespace |
| IBON-PUBLISH | SRC-P12 | IBON-NATIVE-FIELD | HOLD | shared quality/LKG/CAS/rollback + independent Owner release, Pages/Android [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4906-L4916) | HARD_HOLD_NO_PUBLICATION; #262 OPEN |

局部 DAG：23 unique nodes / 31 direct edges / acyclic / references resolve；duplicate、cycle、missing reference 負測試拒絕。L9-D～U 的歷史 CI ID 按現行原文保留；本輪以 PR-event 查詢 F/H/U 未回傳 runs，未宣稱重新驗證該三組 CI 或 artifacts。#214 exact-head PR CI 41339576641/job124946523282 SUCCESS（本輪讀回）。#262 [DoD](https://github.com/easonliu714/event_scraper_public/issues/262) 仍要求合法可重複多活動同 ID E2E/獨立 FIELD/CAS/LKG/rollback，及獨立發布授權。不得重跑已驗歷史診斷、不得繞過互動/登入/checkout 或以全頁 regex 補欄位。

## tixCraft 關鍵語義 crosswalk（既有 Gate 定位別名，不新增 Issue）
#253 / SRC-P03 OPEN；歷史 403 是正常來源存取阻塞而非零活動。不同活動及跨來源票務產品各自取證；下表直接依賴僅為局部 evidence/施工關係，非歷史 PR base 或全域 DAG。MINHYUN-403 是 REVIEW 隔離整合時須保留的負證據，不是成功准入條件。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| TIX-HTTP-BASELINE | SRC-P03 | 既有前置及安全准入 | HISTORICAL_HTTP403 | #253 historical 2026-10-26 HTTP403 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4905-L4916) | no current availability/empty inventory inference |
| TIX-WTE-VIP | SRC-P03 | 既有前置及安全准入 | ENGINEERING_PASS_INDEXED_REVIEW | #223 CI 41391342897; 11 receipts; 26_wte vs 26_wte_v [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2619-L2668) | VIP upgrade/fee ≠ admission; year contradiction HOLD; no numeric zero as missing |
| TIX-FOREVER-SHUTTLE | SRC-P03 | 既有前置及安全准入 | ENGINEERING_PASS_INDEXED_REVIEW | #230 CI 41410874511; 8 receipts; 26_forever vs 26_busffdome [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2708-L2709) | transport/accessible tier/fee ≠ general price; release ≠ show/current stock |
| TIX-YOUNGK | SRC-P03 | 既有前置及安全准入 | HISTORICAL_INDEXED_REVIEW | 26_youngk 11/28 added show vs 11/29; general/VIP/system fee separate [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3651-L3658) | not native receipt or accepted FIELD |
| TIX-MINHYUN-403 | SRC-P03 | 既有前置及安全准入 | NATIVE_POLICY_STOP | 26_minhyun 1 robots attempt HTTP403; LIST/DETAIL/identity/FIELD/LKG=0; CI 42132813158 artifact 13464445805 (historical evidence) [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3735-L3743) | NEVER_RERUN consumed probe; no bypass |
| TIX-AFTP-ADAPTER | SRC-P03 | 既有前置及安全准入 | ENGINEERING_PASS_INDEXED_ONLY | A_TIXCRAFT exact_detail/inspect_pair; 26_aftp; CI 42199824066 (historical evidence) [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3835-L3842) | no native receipt; reject foreign host/id/session |
| TIX-AFTP-403 | SRC-P03 | TIX-AFTP-ADAPTER | NATIVE_POLICY_STOP | CI 42205938533 artifact 13495839026; 1 robots attempt 403, no LIST/DETAIL [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3843-L3848) | NEVER_RERUN consumed marker; CI SUCCESS ≠ source success |
| TIX-MINHYUN-REVIEW-PIPELINE | SRC-P03 | TIX-MINHYUN-403 | ENGINEERING_PASS_CALLER_ONLY | CI 42461218668; 306 tests; caller HTML into REVIEW/CAS [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4343-L4351) | no repeated GET, no native FIELD or Body LKG |
| TIX-NEW-SCOPE | SRC-P03 | 既有前置及安全准入 | HOLD | independently lawful source-specific terms/robots/claim/budget + Owner authorization; resolve previous stops [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4359-L4361) | 403/429 STOP; do not retry consumed probe; cached robots not authority |
| TIX-NATIVE-FIELD | SRC-P03 | TIX-NEW-SCOPE | HOLD | repeatable LIST→same-ID DETAIL→independent role evidence; conflict quarantine [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4343-L4351) | #253 product DoD; no current accepted field |
| TIX-PUBLISH | SRC-P03 | TIX-NATIVE-FIELD | HOLD | shared quality/LKG/CAS/rollback + independent Owner release/Pages/Android [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4905-L4916) | HARD_HOLD_NO_PUBLICATION; #253 OPEN |

局部 DAG：11 unique nodes / 4 direct edges / acyclic / references resolve；duplicate、cycle、missing reference 三項負測試拒絕。#223/#230/#236 四個固定 HEAD PR-event CI 41391342897、41410874511、42205938533、42461218668 本輪獨立查詢 SUCCESS；其他歷史 CI/Artifact 按原文保留，未重下載、未重跑。#253 [原始 DoD](https://github.com/easonliu714/event_scraper_public/issues/253) 仍要求可重複多活動同 ID E2E/獨立 FIELD/CAS/LKG/rollback 及獨立發布授權。禁止把索引頁或 caller HTML 當新 native receipt、將折扣/套票/交通/手續費當入場價格，或從售票/釋票推導演出/庫存；兩次原生 robots403 保留，不再探測。

## KHAM 關鍵語義 crosswalk（既有 Gate 定位別名，不新增 Issue）
#254 / SRC-P04 OPEN。兩條不同證據鏈：L9-W～AC 的歷史清單與標題定位診斷，以及 #228/#229 的特定跨來源商品／票種角色 REVIEW；不得把後者當前者兩筆同 Product ID 身分修復。直接依賴僅局部 evidence/施工關係，非全域 DAG/PR base。保留原始 L7-B 歷史零值與未證根因。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| KHAM-W | SRC-P04 | 既有前置及安全准入 | HISTORICAL_LINK_REVIEW | 40775864493 / 12854207689; HTTP200, 44 anchors, 10 pattern links [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L188-L194) | historical L7-B zero root cause unresolved |
| KHAM-X | SRC-P04 | KHAM-W | HISTORICAL_SELECTOR_REVIEW | 40784134457 / 12858063173; 10 original selector / PRODUCT_ID / anchor titles [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L179-L186) | not 10 verified events; preserve initial fixture CI failure |
| KHAM-Y | SRC-P04 | KHAM-X | HISTORICAL_OBJECT_REVIEW | 40790894717 / 12860709898; 10 provisional create_event_obj; 38 tests [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L170-L176) | not permanent parser fix; preserve first two CI failures |
| KHAM-Z | SRC-P04 | KHAM-Y | HISTORICAL_IDENTITY_HOLD | 40798083288 / 12864821858; two same-product HTTP200, 0 H1/H2 parity [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L161-L168) | source exception precedence repaired; no wrong-title inference |
| KHAM-AA | SRC-P04 | KHAM-Z | HISTORICAL_TOPOLOGY_HOLD | 40803982844 / 48 tests; bounded region zero or over-cap null [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L152-L159) | null not zero; iframe existence not ownership; no global regex |
| KHAM-AB | SRC-P04 | KHAM-AA | HISTORICAL_IFRAME_HOLD | 40809856495 / 12869148942; 0 same-origin readable, 0 exact title [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L145-L150) | no cross-origin inspection; broad overflow HOLD |
| KHAM-AC | SRC-P04 | KHAM-AB | ENGINEERING_PASS_IDENTITY_HOLD | 40814681972 / 12872031546; 36 tests; two detail titles 0 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L138-L143) | HOLD_NO_BOUND_TOPLEVEL_TITLE; rotate not repeat short-window |
| KHAM-228-EDGE | SRC-P04 | 既有前置及安全准入 | INDEXED_CROSS_SOURCE_REVIEW | TMC venue→KHAM P1DF32E2 introduction; SHOW vs SALE; six advertised bands [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2684-L2685) | venue Event ID ≠ KHAM PRODUCT_ID ≠ Session; no checkout |
| KHAM-228-SELECTION | SRC-P04 | KHAM-228-EDGE | ENGINEERING_PASS_INDEXED_REVIEW | 41403356017 / 13122427383; 6→9 REVIEW; separate standard and wheelchair rows [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2696-L2697) | strikethrough ≠ inventory; wheelchair ≠ general minimum; no native _00.aspx GET |
| KHAM-229-VENUE | SRC-P04 | KHAM-228-EDGE | ENGINEERING_PASS_INDEXED_REVIEW | 41403217073 exact head #229; venue and ticket product role crosscheck [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2686-L2697) | not independent native KHAM identity or FIELD |
| KHAM-TMC-INDEPENDENT-AUTHORITY | SRC-P04 | KHAM-228-SELECTION, KHAM-229-VENUE | HOLD | historical TMC Body LKG1/SHOW HALL2 REVIEW; independent sealed lawful non-checkout authority absent [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3952-L3956) | TMC evidence not KHAM native receipt; historical snapshot not current freshness; rotate |
| KHAM-NEW-SCOPE | SRC-P04 | 既有前置及安全准入 | HOLD | new source-specific terms/robots/claim/budget + Owner authority [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3952-L3956) | no consumed probe replay or checkout GET; old scope not reusable |
| KHAM-NATIVE-FIELD | SRC-P04 | KHAM-NEW-SCOPE | HOLD | repeatable multi-event LIST→same-ID DETAIL→independent FIELD [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L138-L143) | separate Product/Session and typed roles; #254 DoD |
| KHAM-PUBLISH | SRC-P04 | KHAM-NATIVE-FIELD | HOLD | shared quality/LKG/CAS/rollback and independent Owner authorization; Pages/Android [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3952-L3956) | HARD_HOLD_NO_PUBLICATION; #254 OPEN |

局部 DAG：14 unique nodes / 12 direct edges / acyclic / references resolve；duplicate、cycle、missing reference 三項負測試拒絕。#68/#228/#229 exact-head CI 40814681972、41403356017、41403217073 本輪獨立查詢 SUCCESS；W/Y/Z PR-event lookup 無 runs，原歷史 CI/Artifact 按原文保留，未重跑或重下載。#254 [原始 DoD](https://github.com/easonliu714/event_scraper_public/issues/254) 仍要求合法可重複多活動同 ID E2E/獨立 FIELD/CAS/LKG/rollback 及獨立發布授權。禁止把索引/歷史 TMC LKG/fixture 當新 KHAM native receipt、劃線當售罄、_00.aspx 訂購頁 native GET、重跑已消耗 Gate。

## UDN 關鍵語義 crosswalk（既有 Gate 定位別名，不新增 Issue）
#256 / SRC-P06 OPEN。歷史 L7-B 6 LIST / 1 title parity、ITF 價格/退款角色、Shrek adapter/robots302、caller REVIEW bridge 分別保留，不能拼成一條 native E2E。直接依賴是局部 evidence/施工關係，非 PR base 或全域 DAG。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| UDN-L7B | SRC-P06 | 既有前置及安全准入 | HISTORICAL_LIST_IDENTITY_REVIEW | 6 LIST candidates / 1 detail title parity; source #36 CI40353636708 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1039-L1046) | not six verified events or native current freshness |
| UDN-ITF-ROLE | SRC-P06 | 既有前置及安全准入 | INDEXED_REVIEW | P1FSZGF7: 11 typed REVIEW receipts; 150/180/200 separate sale tiers; exhibition opening hours separate [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2038-L2043) | PRODUCT_ID not Session; banner price not checkout |
| UDN-ITF-URL | SRC-P06 | UDN-ITF-ROLE | ENGINEERING_PASS | L9-CC #167 exact e7384f2 CI41195292961 36/36; malformed query ValueError fail closed; supersedes initial 35/35 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2045-L2050) | no GET or formal FIELD |
| UDN-MEMBER-BOUNDARY | SRC-P06 | UDN-ITF-ROLE | ACCESS_HOLD | ACCESS_BOUNDARY_MEMBER_CHECKOUT_NO_PUBLIC_SESSION_ID [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2053-L2058) | no member login/checkout/bypass; no public Session/inventory proof |
| UDN-REFUND-CONFLICT | SRC-P06 | UDN-ITF-ROLE | INDEXED_CONFLICT_HOLD | generic three-day-before vs 11/09 18:00 event-specific refund; proposed L9-CX [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2372-L2372) | not a completed new gate or auto-selected cutoff |
| UDN-HTTP429 | SRC-P06 | 既有前置及安全准入 | HISTORICAL_STOP | UDN alternative-source discovery HTTP429 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2124-L2124) | no repeat or bypass |
| UDN-SHREK-EDGE | SRC-P06 | 既有前置及安全准入 | INDEXED_REVIEW | P1AEBJG5 HOME→same product non-checkout DETAIL [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3811-L3811) | advertised show range/venue/price not native FIELD |
| UDN-ADAPTER | SRC-P06 | UDN-SHREK-EDGE | ENGINEERING_PASS | A_UDN exact_detail/exact_list_edges/inspect_pair; 215/215 historical tests [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3821-L3823) | strict source-local identity and sibling/checkout negatives |
| UDN-ROBOTS302 | SRC-P06 | UDN-ADAPTER | NATIVE_POLICY_HOLD | 2026-11-06 07:57 UTC 1 robots attempt HTTP302; no redirect; LIST/DETAIL/identity/FIELD/LKG=0 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3821-L3823) | consumed marker NEVER_RERUN; historical 429 separate |
| UDN-SERIALIZATION | SRC-P06 | UDN-ROBOTS302 | ENGINEERING_PASS | #236 78346f9 CI42184338106; fixed literal backslash+n JSON suffix; probe artifact immutable [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3823-L3825) | not repeat native; original probe CI42184217534 archived |
| UDN-REVIEW-BRIDGE | SRC-P06 | UDN-ADAPTER | ENGINEERING_PASS_CALLER_ONLY | 88a2496 CI42353210361 259/259; durable adapter-specific REVIEW slot; CAS [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4077-L4085) | fixture only; cannot count native Body LKG/FIELD |
| UDN-NEW-SCOPE | SRC-P06 | 既有前置及安全准入 | HOLD | independent legal terms/robots/claim/budget + applicable owner authority; preserve 429/302 consumed state [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3821-L3825) | no repeated GET or checkout |
| UDN-NATIVE-FIELD | SRC-P06 | UDN-NEW-SCOPE | HOLD | repeatable multi-event exact LIST→DETAIL and independent field authority per #256 [原文](https://github.com/easonliu714/event_scraper_public/issues/256) | no product/session conflation; no current verified FIELD |
| UDN-PUBLISH | SRC-P06 | UDN-NATIVE-FIELD | HOLD | shared LKG/CAS/rollback and separate authorized release/Pages/Android [原文](https://github.com/easonliu714/event_scraper_public/issues/256) | HARD_HOLD_NO_PUBLICATION; OPEN |

局部 DAG：14 unique nodes / 9 direct edges / acyclic / references resolve；duplicate、cycle、missing reference 三項負測試拒絕。#167/#236 三個固定 HEAD CI41195292961、42184338106、42353210361 本輪獨立查詢 SUCCESS，歷史原始 native probe 42184217534 不重跑，Artifact 未重下載。#256 的正式 DoD 仍 HOLD；歷史會員 checkout、HTTP429、robots302 與退款矛盾不能當已解除；L9-CX 是待續假說而非已驗收施工。

## FamiTicket 關鍵語義 crosswalk（既有 Gate 定位別名，不新增 Issue）
#257 / SRC-P07 OPEN；歷史 L7-B、HTML/iframe drift、不同票種的 source-reader、原生 robots 失敗與共用歷史 REVIEW/Core 各自分層。直接依賴僅局部 evidence/施工關係，非全域 DAG 或 PR base。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| FAMI-L7B | SRC-P07 | 既有前置及安全准入 | HISTORICAL_LIST_REVIEW | 40 LIST candidates, title parity 0; #36 CI40353636708 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1039-L1046) | not 40 verified events |
| FAMI-HTML-TITLE | SRC-P07 | 既有前置及安全准入 | HISTORICAL_DETAIL_REVIEW | #95 CI40962223044; HTTP200 128352 bytes, exact heading + info marker [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1603-L1606) | no formal FIELD |
| FAMI-IFRAME-DRIFT | SRC-P07 | FAMI-HTML-TITLE | HISTORICAL_IDENTITY_HOLD | #99 CI40976366472; later same detail HTTP200 796 bytes iframe-only [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1623-L1625) | do not infer permanent outage or follow iframe/bypass/retry |
| FAMI-VOUCHER | SRC-P07 | 既有前置及安全准入 | ENGINEERING_PASS_REVIEW | #208 CI41291006508; film exchange voucher, release/refund role separation [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2464-L2464) | not a screening Session or SHOW |
| FAMI-ULTRA | SRC-P07 | 既有前置及安全准入 | ENGINEERING_PASS_INDEXED_REVIEW | #218 CI41359957045; event date, venue, entry cutoff, surcharge, transport discount [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2542-L2542) | EEGA cutoff not SHOW_START; surcharge not general admission; no stock |
| FAMI-ITF | SRC-P07 | 既有前置及安全准入 | INDEXED_REVIEW | #219 Fami ITF exact opaque detail; date/venue REVIEW; TaiNEX709 generic title different [原文](https://github.com/easonliu714/event_scraper_public/pull/219) | not cross-source exact identity, button not checkout |
| FAMI-ITF-TYPED-GUARD | SRC-P07 | FAMI-ITF | ENGINEERING_PASS | #219 CI41374970449; numeric zero and boolean False not absent claim [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2564-L2573) | no fake ticket price/session/inventory; no native GET |
| FAMI-TECA | SRC-P07 | 既有前置及安全准入 | ENGINEERING_PASS_INDEXED_REVIEW | #221 CI41380595261; 9 source-owned receipts; separate single/two-day presale/regular roles [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2582-L2583) | no general minimum/checkout/Session; exhibition hours not showtime |
| FAMI-NATIVE-ULTRA-EDGE | SRC-P07 | FAMI-ULTRA | HISTORICAL_TRANSPORT_ONLY | CI42117985363 artifact13457572480; HTTP200 LIST but exact edge title HOLD; DETAIL0 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3708-L3716) | consumed probe; policy subsequently invalidated |
| FAMI-ROBOTS-MIME | SRC-P07 | FAMI-NATIVE-ULTRA-EDGE | ENGINEERING_PASS_POLICY_HOLD | #236 CI42126350982; identical 193376-byte robots/Home SHA; require text/plain, explicit UA, no identical body [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3722-L3724) | prior ROBOTS_ALLOW invalid; no repeated probe or policy bypass |
| FAMI-MULTISOURCE-REVIEW | SRC-P07 | FAMI-TECA | ENGINEERING_PASS_HISTORICAL_ONLY | #247 reused TECA reader and common candidate Core; 9 Fami roles of 15 combined; isolated LKG [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4690-L4694) | historical replay not new native FIELD; source bindings validated |
| FAMI-REPLAY-CLOCK | SRC-P07 | FAMI-MULTISOURCE-REVIEW | ENGINEERING_PASS | #247 fixed replay clock 2026-11-02T06:55:00+08:00; CI42812178513 historical [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4743-L4748) | not original HTTP timestamp; prevent forged freshness |
| FAMI-RAW-PAIR | SRC-P07 | FAMI-MULTISOURCE-REVIEW | ENGINEERING_PASS_UNATTESTED | #247 current 30ab2f8 CI44519326003; inspect_raw_pair/archive/verify/plan reused [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5127-L5131) | caller bytes identity-only; no LKG promotion or native authority |
| FAMI-NEW-SCOPE | SRC-P07 | 既有前置及安全准入 | HOLD | independent legal terms/robots/claim/budget and applicable Owner authority [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4685-L4694) | no consumed probe repeat; no Fami new GET without authority |
| FAMI-NATIVE-FIELD | SRC-P07 | FAMI-NEW-SCOPE | HOLD | repeatable multi-event exact LIST→DETAIL, independent source roles and freshness per #257 [原文](https://github.com/easonliu714/event_scraper_public/issues/257) | no raw caller replay as native; unresolved iframe and policy HOLD |
| FAMI-PUBLISH | SRC-P07 | FAMI-NATIVE-FIELD | HOLD | shared LKG/CAS/rollback + separate release/Pages/Android authority [原文](https://github.com/easonliu714/event_scraper_public/issues/257) | HARD_HOLD_NO_PUBLICATION; OPEN |

局部 DAG：16 unique nodes / 9 direct edges / acyclic / references resolve；duplicate、cycle、missing reference 三項負測試拒絕。#208/#218/#219/#221/#236/#247 六個固定 HEAD CI41291006508、41359957045、41374970449、41380595261、42126350982、44519326003 本輪獨立查詢 SUCCESS；其他歷史 CI/Artifact 保留，未重跑或重下載。#257 正式 DoD 尚 HOLD；歷史 robots HTML fallback 不得視為合法准入，caller raw pair 不得提升 native LKG，保留 PWA 按需刷新且不新增 Publisher schedule。

## ERA 年代關鍵語義 crosswalk（既有 Gate 定位別名，不新增 Issue）
#258 / SRC-P08 OPEN。L7-B 歷史清單與 AV→BB 結構診斷、不同跨來源產品邊各自分層；局部依賴非 PR base 或全域 DAG。BB 已定位非 HTTPS 根因，不重做 BA/BB、不把診斷 PASS 當 SESSION/FIELD。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| ERA-L7B | SRC-P08 | 既有前置及安全准入 | HISTORICAL_LIST_REVIEW | 28 LIST candidates, no title parity established [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1039-L1046) | not verified events |
| ERA-AV | SRC-P08 | 既有前置及安全准入 | ENGINEERING_PASS_HISTORICAL_REVIEW | #101 CI40982374572; P1GFK34F HOME/DETAIL HTTP200, exact H1 and role headings [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1632-L1636) | Product ID not Session; FIELD0 |
| ERA-AW | SRC-P08 | ERA-AV | HISTORICAL_SCOPE_HOLD | #103 CI40989430932; immediate siblings no session table; Chinese boundary/newline defects fixed [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1644-L1651) | no global date/refund promotion |
| ERA-AX | SRC-P08 | ERA-AW | HISTORICAL_TOPOLOGY_REVIEW | #106 CI40994721273; one level higher parent has bounded table [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1654-L1661) | not field acceptance |
| ERA-AY | SRC-P08 | ERA-AX | HISTORICAL_ROW_REVIEW | #107 CI41000485930; table 2 rows, date token hint [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1664-L1666) | no unique session ID |
| ERA-AZ | SRC-P08 | ERA-AY | ENGINEERING_PASS_ROLE_HOLD | #109 CI41005326759; 3 th/3 td, date/time/anchor; header role count0, session ID hint0 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1674-L1676) | no inferred price/show/session |
| ERA-BA | SRC-P08 | ERA-AZ | ENGINEERING_PASS_URL_HOLD | #111 CI41010935815; row anchor fails HTTPS/credential/port safety [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1684-L1686) | no follow; original component unknown |
| ERA-BB | SRC-P08 | ERA-BA | HISTORICAL_ROOT_DIAGNOSTIC_PASS | #113 CI41016639794; NON_HTTPS_SCHEME confirmed [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1692-L1696) | diagnostic closed not session/field; do not repeat or loosen HTTPS |
| ERA-XCZ-EDGE | SRC-P08 | 既有前置及安全准入 | INDEXED_REVIEW | #162 P1CXDGLJ venue bulletin row 2 direct ERA URL, ticket title/date/session not rendered [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1986-L1991) | no venue price as ticket price; no repeat shell |
| ERA-NTPC-EDGE | SRC-P08 | 既有前置及安全准入 | ENGINEERING_PASS_INDEXED_REVIEW | #193 CI41258691918; P1FKLQFW title with organizer prefix; venue 11/01 14:30 vs product header 10/31–11/01 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2257-L2257) | header not show/sale/session; 3 REVIEW, FIELD0 |
| ERA-NEW-SCOPE | SRC-P08 | 既有前置及安全准入 | HOLD | independent new compliant source scope and authorization [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1692-L1696) | preserve consumed history; no unsafe anchor |
| ERA-NATIVE-FIELD | SRC-P08 | ERA-NEW-SCOPE | HOLD | repeatable multi-event exact LIST→DETAIL and independent role provenance [原文](https://github.com/easonliu714/event_scraper_public/issues/258) | no inferred Session; #258 DoD |
| ERA-PUBLISH | SRC-P08 | ERA-NATIVE-FIELD | HOLD | shared deterministic LKG/CAS/rollback and independently authorized release/Pages/Android [原文](https://github.com/easonliu714/event_scraper_public/issues/258) | HARD_HOLD_NO_PUBLICATION |

局部 DAG：13 unique nodes / 8 direct edges / acyclic / references resolve；duplicate、cycle、missing reference 三項負測試拒絕。#101/#109/#111/#193 四個固定 HEAD CI40982374572、41005326759、41010935815、41258691918 本輪獨立查詢 SUCCESS；其他歷史 CI/Artifact 保留未重跑／重下載。#258 正式 DoD 仍 HOLD，禁止重複擷取 P1GFK34F、放寬 HTTPS、推定 session 或將 venue header 作正式欄位。

## TixFun 關鍵語義 crosswalk（既有 Gate 定位別名，不新增 Issue）
#259 / SRC-P09 OPEN。L7-B、BC→BE 原生 identity/role scope、CE/CK/CL indexed roles、NZNY/native robots 分開保存，不拼接成單一 E2E。局部依賴非 PR base 或全域 DAG。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| TIXFUN-L7B | SRC-P09 | 既有前置及安全准入 | HISTORICAL_LIST_REVIEW | 24 LIST candidates, no verified detail parity [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1039-L1046) | not verified events |
| TIXFUN-BC | SRC-P09 | 既有前置及安全准入 | ENGINEERING_PASS_HISTORICAL_REVIEW | #115 CI41022953825; Q01ZROKD HOME/DETAIL HTTP200, exact heading [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1704-L1706) | Product ID not Session; FIELD0 |
| TIXFUN-BD | SRC-P09 | TIXFUN-BC | HISTORICAL_ROLE_REVIEW | #117 CI41029345199; 8 local nodes, 0 exact role labels [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1723-L1723) | no accepted date/price/sale/refund |
| TIXFUN-BE | SRC-P09 | TIXFUN-BD | ENGINEERING_PASS_SCOPE_HOLD | #119 CI41037311140; corrected footer escape; five bounded scopes zero exact labels/hints [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1725-L1726) | HOLD_NO_EXACT_SCOPE_LABELS_ROTATE_SOURCE; no repeat scope probes |
| TIXFUN-CE | SRC-P09 | 既有前置及安全准入 | ENGINEERING_PASS_INDEXED_REVIEW | #170 CI41208010630; Q029ZSDJ product range 12/19–20, price band 600–3000, separate sale/discount [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2073-L2075) | 8 REVIEW; no Session ID/checkout/inventory |
| TIXFUN-CK | SRC-P09 | 既有前置及安全准入 | INDEXED_REVIEW | #182 Q023RA4H range 2026-11-06–2027-03-06, price band 800–3200, single Chiayi performance postponed 2026-09-05→2027-03-06 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2170-L2173) | historical refund exception not current absolute cutoff, title variants retained |
| TIXFUN-CL | SRC-P09 | TIXFUN-CK | ENGINEERING_PASS_INDEXED_REVIEW | #184 CI41240899491; conditional Culture Coin youth 1800→300, Keelung eligible 88% price [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L2188-L2191) | not universal minimum or session price; no repeated GET |
| TIXFUN-NZNY-EDGE | SRC-P09 | 既有前置及安全准入 | INDEXED_IDENTITY_HOLD | Q029NZNY indexed HOME→DETAIL, no exact event-local heading, displayed NT$0 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3772-L3772) | not free general admission or native identity |
| TIXFUN-NATIVE-ADAPTER | SRC-P09 | TIXFUN-NZNY-EDGE | ENGINEERING_PASS | #236 a1ee88d CI42159501293; strict product href, unique title in MAIN/ARTICLE, bounded robots policy [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3780-L3782) | 200/200 historical; no checkout or inferred fields |
| TIXFUN-ROBOTS302 | SRC-P09 | TIXFUN-NATIVE-ADAPTER | NATIVE_POLICY_HOLD | one robots GET HTTP302, blocked redirect; native HTTP200/LIST/DETAIL/identity/FIELD/LKG=0 [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3780-L3785) | consumed probe; no repeat without new independent authority |
| TIXFUN-NEW-SCOPE | SRC-P09 | 既有前置及安全准入 | HOLD | new compliant source scope and applicable owner authority [原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3781-L3785) | no consumed probe repeat or captcha/checkout bypass |
| TIXFUN-NATIVE-FIELD | SRC-P09 | TIXFUN-NEW-SCOPE | HOLD | repeatable multi-event exact LIST→DETAIL, field authority per #259 [原文](https://github.com/easonliu714/event_scraper_public/issues/259) | no Product ID as Session, no conditional price as general price |
| TIXFUN-PUBLISH | SRC-P09 | TIXFUN-NATIVE-FIELD | HOLD | shared LKG/CAS/rollback and separate release/Pages/Android authority [原文](https://github.com/easonliu714/event_scraper_public/issues/259) | HARD_HOLD_NO_PUBLICATION |

局部 DAG：13 unique nodes / 7 direct edges / acyclic / references resolve；duplicate、cycle、missing reference 三項負測試拒絕。#115/#119/#170/#184/#236 五個固定 HEAD CI41022953825、41037311140、41208010630、41240899491、42159501293 本輪獨立查詢 SUCCESS；BD/CK 歷史資訊保留，未重跑或重新下載 Artifact。#259 正式 DoD 尚 HOLD；BE scope 零角色、CL 條件價格、robots302 禁止重複或推定正式欄位。

## ER-WO-20261207-01 G01 Event Go 身分缺口（局部映射）
#260 SRC-P10 OPEN; 4 nodes/2 direct edges. Separate historical L7B and BF samples; no source-ready inference.

| Node | Dependency | Evidence / state |
|---|---|---|
| EG-L7B | 獨立歷史證據 | historical LIST 38 / 1 parity; not this sample |
| EG-BF-LIST | 獨立歷史證據 | historical 40 distinct same-origin title edges HTTP200 |
| EG-BF-DETAIL | EG-BF-LIST | 9 H1/H2; exact match 0; HOLD_DETAIL_TITLE_MISMATCH_OR_AMBIGUITY |
| EG-NATIVE-FIELD-HOLD | EG-BF-DETAIL | FIELD0; no inferred Event ID/session/date/price; no repeat GET |

[Historical BF](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1733-L1735); [L7B](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1039-L1046). #121 fixed HEAD 0e06522defba61f642c4085d58641db491efb43d, CI41044766796 SUCCESS metadata re-read; no rerun. DAG 4/2 + 3 negative checks PASS; formal FIELD0, NEVER_RERUN/HARD_HOLD_NO_PUBLICATION. G02 separate status role task.

## ER-WO-20261208-02 G02 Event Go 狀態矛盾（局部映射）
#260 SRC-P10 OPEN; 3 nodes/2 direct edges. Indexed BX is separate from native BF/G01.

| Node | Dependency | Evidence / state |
|---|---|---|
| EG-BX-INDEXED-ID | 獨立歷史證據 | indexed official direct same-ID 217fef2dc4986456b0a0da9b113f8dec; separate from BF native sample |
| EG-BX-ROLE | EG-BX-INDEXED-ID | six source-bound REVIEW receipts; EVENT_TIME / VENUE / PRICE_CLASS / SALE_BANNER / TICKET_BADGE |
| EG-BX-STATUS-HOLD | EG-BX-ROLE | HOLD_CONFLICTING_SALE_BANNER_AND_TICKET_BADGE; 結束售票 vs 熱賣中 NT$0; no inferred open, inventory, general price or formal FIELD |

[Historical BX](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1948-L1950); #157 fixed HEAD 56275e2693d82f3f2bd1bf4843c496bff215fa13, CI41174492027 SUCCESS metadata re-read. DAG 3/2 + 3 negatives PASS. Six REVIEW, formal FIELD0; no new GET or replay. NEVER_RERUN/HARD_HOLD_NO_PUBLICATION.

## ER-WO-20261208-03 G03 BeClass 歷史候選及 Android 邊界（局部映射）
#261 SRC-P11 OPEN; 3 nodes/2 direct edges.

| Node | Dependency | Evidence/state |
|---|---|---|
| BC-P12-UAT | 歷史獨立證據 | Historical Android selftest/preflight/build/verify PASS; candidate only |
| BC-P12-FIELD-HOLD | BC-P12-UAT | First course date UNKNOWN; second date present; conflicting venue HOLD; no source-ready inference |
| BC-P13-CANDIDATE | BC-P12-FIELD-HOLD | Bounded adjacent DOM label/date candidate; offline AB required; no new GET or production change |

[Historical P12/P13](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1390-L1406); [L7B](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1039-L1046). Android PASS does not accept FIELD; historical HTTP403 stop; source/test/CI independently UNVERIFIED; no guessed ZIP path, no GET. DAG 3/2, 3 negative checks PASS. NEVER_RERUN/HARD_HOLD_NO_PUBLICATION.

## ER-WO-20261209-04 G04 華山1914 原生同路徑 REVIEW LKG（局部映射）
#263 SRC-P13 OPEN; 3 nodes/2 direct edges.

| Node | Dependency | Evidence/state |
|---|---|---|
| HS-NATIVE-PATH | 歷史獨立證據 | Historical native LIST/DETAIL 2/2 HTTP200, exact LIST anchor→same DETAIL path→H1; path SHA is local surrogate, not official numeric Event ID |
| HS-REVIEW-LKG | HS-NATIVE-PATH | Isolated atomic REVIEW LKG=1; title REVIEW=1; fixed candidate Core/CAS, not formal feed |
| HS-FIELD-HOLD | HS-REVIEW-LKG | Numeric event ID=0, independent date/time/hall FIELD=0; no repeat GET or publication |

[Historical #236](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3395-L3402). Fixed HEAD 4a853e3d9edc844ce3058174b111172cb06d8d04, CI41833948383 SUCCESS metadata independently re-read, historical 86/86. Artifact historical ZIP verification retained, not re-downloaded. DAG 3/2, 3 negatives PASS. Native historical REVIEW LKG1 is not FIELD/GOLDEN/PUBLISH. No GET or production changes.

## ER-WO-20261209-05 G05 松山第二 UUID 身分 HOLD 與 SEO fallback（局部映射）
#264 / SRC-P14 OPEN; 3 nodes / 2 direct dependencies (local mapping only).

| Node | Dependency | Evidence/state |
|---|---|---|
| SS-SECOND-UUID | Historical native evidence | UUID 3b2101fd-cbb3-48ec-b23c-496880df5626, LIST/DETAIL HTTP200 2/2, consumed one-shot |
| SS-HEADING-HOLD | SS-SECOND-UUID | exact heading 0; native same-ID LKG 0; identity/FIELD HOLD |
| SS-SEO-FALLBACK | SS-HEADING-HOLD | Offline unique exact OG title + exact canonical UUID URL; duplicate/mismatch rejected; native SEO UNVERIFIED |

[Historical evidence](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L3580-L3584); native CI41977716279 / artifact13391954721 historical, no replay. [Engineering CI41990978243](https://github.com/easonliu714/event_scraper_public/actions/runs/41990978243) SUCCESS, historical 133/133 offline. Native metadata UNVERIFIED; prior LKG retained; no new GET/identity/FIELD/Golden/publication; buyer-only vs public hours separate. DAG 3/2 + cycle/unknown endpoint/duplicate node negative checks PASS. NEVER_RERUN/HARD_HOLD_NO_PUBLICATION.

## GOV-02 相容性增量（非新產品 Gate）
- 2026-12-05：靜態讀取器檢查涵蓋 #243 24、#245 4、#246 3、Source main 5，合計36個精確 ref/path 版本；只有 main 的 `docs/platform_status.json` 命中兩份 canonical 名稱（sourceAuthority.governanceDocuments），其餘35版本無指定字串命中。兩 canonical 路徑、現行 #8 branch 均保留；正式 JSON 不修改。
- 正式 data/status JSON 形狀與歷史 exporter schema 差異已分開映射（見同分支 Architecture 的 Reader／Schema 實證）。不把歷史 optional 欄位當正式 snapshot 遺失錯誤；未全域證明相容。
- 31 個既有局部語義節點／26 條直接依賴保留；新增 OPENTIX 7 節點／8 條直接依賴（合計 38／34；再新增 ibon 23／31，累計 61／65；再新增 tixCraft 11／4，累計 72／69；再新增 KHAM 14／12，累計 86／81；再新增 UDN 14／9，累計 100／90；再新增 FamiTicket 16／9，累計 116／99；再新增 ERA 13／8，累計 129／107；再新增 TixFun 13／7，累計 142／114；再新增 Event Go G01 4／2，累計 146／116；再新增 Event Go G02 3／2，累計 149／118；再新增 BeClass G03 3／2，累計 152／120；再新增 華山 G04 3／2，累計 155／122；再新增 松山 G05 3／2，累計 158／124，局部非全域），未映射來源與未掃描 reader 仍 HOLD；無切換授權。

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

- 本輪新增准入工程結案定位（不取代歷史原文）：[現行增量](https://github.com/easonliu714/event_scraper_public/blob/3628064edd9ae6d33bfc1358333c06d29c6c317f/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5370-L5377)。
