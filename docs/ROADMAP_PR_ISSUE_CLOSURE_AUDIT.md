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

## GOV-02 相容性增量（非新產品 Gate）
- 2026-12-05：靜態讀取器檢查涵蓋 #243 24、#245 4、#246 3、Source main 5，合計36個精確 ref/path 版本；只有 main 的 `docs/platform_status.json` 命中兩份 canonical 名稱（sourceAuthority.governanceDocuments），其餘35版本無指定字串命中。兩 canonical 路徑、現行 #8 branch 均保留；正式 JSON 不修改。
- 正式 data/status JSON 形狀與歷史 exporter schema 差異已分開映射（見同分支 Architecture 的 Reader／Schema 實證）。不把歷史 optional 欄位當正式 snapshot 遺失錯誤；未全域證明相容。
- 31 個既有局部語義節點／26 條直接依賴保留；新增 OPENTIX 7 節點／8 條直接依賴（合計 38／34；再新增 ibon 23／31，累計 61／65；再新增 tixCraft 11／4，累計 72／69，局部非全域），未映射來源與未掃描 reader 仍 HOLD；無切換授權。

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
