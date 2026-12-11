# 活動暨售票雷達｜Roadmap、PR、Issue 稽核（GOV-02 候選）

> GOV-02 精簡候選，僅獨立遷移分支，未切換權威；現行 PR #8 及最新 Owner/GitHub 證據仍有效。以下為現行導航的第一版，不是所有歷史子 Gate 的語義驗收。原始文件完整保留於 a9a0839c7cb10aa97a4555ca587473de831174d2，所有歷史 PASS、HOLD、撤銷、已消耗 Attempt 依原始 scope。未映射狀態 UNKNOWN，禁止用候選重新授權或重做。 [GOV04 復原定位](#gov04-bootstrap)。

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

## GOV02-A 23 來源語義覆蓋缺口矩陣（候選、非新增 Gate）

固定盤點基線 `ce6e78b39509bfcc57cb2797171319775b54df54`；原始來源索引 `a9a0839c7cb10aa97a4555ca587473de831174d2` L4905–4927。此矩陣只辨識既有索引與局部映射位置；Issue 為追蹤入口，不宣稱重新核實全部現行 Issue 狀態。每列全域語義與產品閉環均 HOLD，待 GOV02-B 以固定 Source/Test/CI、現行子 Gate／closure／依賴逐項核實；既有 PASS、158 局部節點／124 依賴、原 G01–05 NEVER_RERUN 及 G06–10 原分母保留。

| Source ID | Issue | 索引存在 | 自身語義覆蓋 | Roadmap 局部 locator | Architecture 局部 locator | 待核實子 Gate／證據缺口 | 原始反查 |
|---|---|---|---|---|---|---|---|
| SRC-P01 | [#251](https://github.com/easonliu714/event_scraper_public/issues/251) | YES | LOCAL_PARTIAL | [L100–102](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L100-L102) | [L42–45](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L42-L45) | HOLD：KKTIX-NATIVE-FIELD；合法 raw pair／獨立 FIELD | [L4905](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4905) |
| SRC-P02 | [#252](https://github.com/easonliu714/event_scraper_public/issues/252) | YES | LOCAL_PARTIAL | [L103–113](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L103-L113) | [L42–45](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L42-L45) | HOLD：ACCU-NATIVE-FIELD；完整 raw pair／獨立 FIELD | [L4906](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4906) |
| SRC-P03 | [#253](https://github.com/easonliu714/event_scraper_public/issues/253) | YES | LOCAL_PARTIAL | [L161–179](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L161-L179) | [L62–70](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L62-L70) | HOLD：TIX-NEW-SCOPE／NATIVE-FIELD／PUBLISH；歷史403與角色邊界 | [L4907](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4907) |
| SRC-P04 | [#254](https://github.com/easonliu714/event_scraper_public/issues/254) | YES | LOCAL_PARTIAL | [L180–201](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L180-L201) | [L71–81](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L71-L81) | HOLD：KHAM-NEW-SCOPE／NATIVE-FIELD／PUBLISH；TMC 跨來源權威不等於 TMC 自身 | [L4908](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4908) |
| SRC-P05 | [#255](https://github.com/easonliu714/event_scraper_public/issues/255) | YES | LOCAL_PARTIAL | [L115–129](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L115-L129) | [L47–52](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L47-L52) | HOLD：OPENTIX-NATIVE-FIELD／PUBLISH；native 2070、獨立權威 | [L4909](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4909) |
| SRC-P06 | [#256](https://github.com/easonliu714/event_scraper_public/issues/256) | YES | LOCAL_PARTIAL | [L202–223](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L202-L223) | [L82–88](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L82-L88) | HOLD：UDN-NEW-SCOPE／NATIVE-FIELD／PUBLISH；退票矛盾與 robots302 | [L4910](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4910) |
| SRC-P07 | [#257](https://github.com/easonliu714/event_scraper_public/issues/257) | YES | LOCAL_PARTIAL | [L224–247](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L224-L247) | [L89–98](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L89-L98) | HOLD：FAMI-NEW-SCOPE／NATIVE-FIELD／PUBLISH；robots MIME、native edge | [L4911](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4911) |
| SRC-P08 | [#258](https://github.com/easonliu714/event_scraper_public/issues/258) | YES | LOCAL_PARTIAL | [L248–268](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L248-L268) | [L99–106](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L99-L106) | HOLD：ERA-NEW-SCOPE／NATIVE-FIELD／PUBLISH；場次表格與安全 anchor | [L4912](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4912) |
| SRC-P09 | [#259](https://github.com/easonliu714/event_scraper_public/issues/259) | YES | LOCAL_PARTIAL | [L269–289](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L269-L289) | [L107–115](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L107-L115) | HOLD：TIXFUN-NEW-SCOPE／NATIVE-FIELD／PUBLISH；延期與 native policy | [L4913](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4913) |
| SRC-P10 | [#260](https://github.com/easonliu714/event_scraper_public/issues/260) | YES | LOCAL_PARTIAL | [L290–312](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L290-L312) | [L116–121](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L116-L121) | HOLD：G01/G02 NEVER_RERUN；EG-NATIVE-FIELD-HOLD／EG-BX-STATUS-HOLD | [L4914](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4914) |
| SRC-P11 | [#261](https://github.com/easonliu714/event_scraper_public/issues/261) | YES | LOCAL_PARTIAL | [L313–323](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L313-L323) | [L122–124](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L122-L124) | HOLD：G03 NEVER_RERUN；BC-P12-FIELD-HOLD／BC-P13-CANDIDATE；Android 邊界 | [L4915](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4915) |
| SRC-P12 | [#262](https://github.com/easonliu714/event_scraper_public/issues/262) | YES | LOCAL_PARTIAL | [L130–160](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L130-L160) | [L53–61](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L53-L61) | HOLD：IBON-NEW-SCOPE／NATIVE-FIELD／PUBLISH；身份／角色／歷史失敗 | [L4916](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4916) |
| SRC-P13 | [#263](https://github.com/easonliu714/event_scraper_public/issues/263) | YES | LOCAL_PARTIAL | [L324–334](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L324-L334) | [L125–127](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L125-L127) | HOLD：G04 NEVER_RERUN；HS-FIELD-HOLD；原生同路徑 REVIEW LKG | [L4917](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4917) |
| SRC-P14 | [#264](https://github.com/easonliu714/event_scraper_public/issues/264) | YES | LOCAL_PARTIAL | [L335–345](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L335-L345) | [L128–130](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L128-L130) | HOLD：G05 NEVER_RERUN；SS-HEADING-HOLD／SS-SEO-FALLBACK；第二 UUID | [L4918](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4918) |
| SRC-P15 | [#265](https://github.com/easonliu714/event_scraper_public/issues/265) | YES | UNMAPPED_HOLD | 無自身映射 | 無自身映射 | HOLD：G06：目錄與活動／Session／calendar 角色、歷史 Source/Test/CI 待核 | [L4919](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4919) |
| SRC-P16 | [#266](https://github.com/easonliu714/event_scraper_public/issues/266) | YES | LOCAL_PARTIAL | [L86–93](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L86-L93) | [L37–40](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L37-L40) | HOLD：TWTC-NEW-SCOPE／FIELD-PUBLISH；consumed robots404／grant 不重試 | [L4920](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4920) |
| SRC-P17 | [#267](https://github.com/easonliu714/event_scraper_public/issues/267) | YES | LOCAL_PARTIAL | [L57–74](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L57-L74) | [L33–40](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L33-L40) | HOLD：MOC-LIST-NATIVE／DETAIL-FIELD；Terms／Android／Claim HOLD，CP7428577414 | [L4921](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4921) |
| SRC-P18 | [#268](https://github.com/easonliu714/event_scraper_public/issues/268) | YES | UNMAPPED_HOLD | 無自身映射 | 無自身映射 | HOLD：G07：同 ID、退票矛盾／FIELD0；固定 Source/Test/CI 待核 | [L4922](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4922) |
| SRC-P19 | [#269](https://github.com/easonliu714/event_scraper_public/issues/269) | YES | UNMAPPED_HOLD | 無自身映射 | 無自身映射 | HOLD：G08：聚合與第一方權威、日期／票價 UNKNOWN；固定 Source/Test/CI 待核 | [L4923](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4923) |
| SRC-V-TPAC | [#250](https://github.com/easonliu714/event_scraper_public/issues/250) | YES | LOCAL_PARTIAL | [L75–85](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L75-L85) | [L37–40](https://github.com/easonliu714/event_scraper_public/blob/ce6e78b39509bfcc57cb2797171319775b54df54/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L37-L40) | HOLD：TPAC-NATIVE-RENEWAL／PUBLISH；35 DETAIL HOLD，歷史 REVIEW 非新 GET | [L4924](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4924) |
| SRC-V-TAINEX | [#270](https://github.com/easonliu714/event_scraper_public/issues/270) | YES | UNMAPPED_HOLD | 無自身映射 | 無自身映射 | HOLD：G09：同 ID REVIEW、雙 release false、robots policy／consumed 422 不重做 | [L4925](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4925) |
| SRC-V-TICC | [#271](https://github.com/easonliu714/event_scraper_public/issues/271) | YES | UNMAPPED_HOLD | 無自身映射 | 無自身映射 | HOLD：G10：detail bId 非 ticket/session、setup 非活動開始；consumed robots404 不重試 | [L4926](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4926) |
| SRC-V-TMC | [#272](https://github.com/easonliu714/event_scraper_public/issues/272) | YES | UNMAPPED_HOLD | 無自身映射 | 無自身映射 | HOLD：TMC 自身 Source/Test/CI、現行子 Gate／角色／准入未核；KHAM 交叉權威僅相關證據 | [L4927](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L4927) |

- 23 唯一索引；17 LOCAL_PARTIAL、6 UNMAPPED_HOLD。G06–10 依 [既有工單](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7550985905) 納入 GOV02-B，TMC 需獨立核對 [#272](https://github.com/easonliu714/event_scraper_public/issues/272)。KHAM-TMC-INDEPENDENT-AUTHORITY 不代表 SRC-V-TMC 已映射。所有原始定位、歷史證據及既有局部段落不搬移、不覆寫。
- GOV02-C 另驗實際 Reader/API/Schema；未完成全域 DoD、Owner 啟用授權前維持 HARD_HOLD_NO_PUBLICATION。

## GOV02-B 六個來源語義與直接依賴（候選）

本節是 [GOV02-A 固定盤點](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7569479332) 的後續候選；舊矩陣、原 G06–10 分母及失敗史保留。開始依賴不是父 Gate 結案或新的來源授權。

| 節點 | 父項 | 開始依賴 | 狀態 | Closure／DoD | HOLD／NEVER_RERUN |
|---|---|---|---|---|---|
| KC-CATALOG | SRC-P15 | 既有前置及安全准入 | HISTORICAL_REVIEW_ONLY | [#265](https://github.com/easonliu714/event_scraper_public/issues/265) 歷史列表與 L7B 是不同樣本：12 張有價商品卡 vs 33 個 list-only 候選；HTTP200 非 LIST PASS。 | 無新 GET；NEVER_RERUN |
| KC-IDENTITY-HOLD | SRC-P15 | KC-CATALOG | HISTORICAL_REVIEW_ONLY | [#265](https://github.com/easonliu714/event_scraper_public/issues/265) 歷史 KidsClub 2 筆 NO_JSONLD_EVENT_NODE；課程／商品目錄非獨立活動或 Ticket Session。 | 無新 GET；NEVER_RERUN |
| KC-CALENDAR-FIELD-HOLD | SRC-P15 | KC-IDENTITY-HOLD | HOLD | [#265](https://github.com/easonliu714/event_scraper_public/issues/265) 課程日期及日曆擷取未核，正式 FIELD／Golden／發布 HOLD。 | HARD_HOLD_NO_PUBLICATION |
| IV-CD-ID | SRC-P18 | 既有前置及安全准入 | HISTORICAL_REVIEW_ONLY | [#268](https://github.com/easonliu714/event_scraper_public/issues/268) 核既有同 ID DETAIL／GAME，不當成新 LIST。 | 無新 GET；NEVER_RERUN |
| IV-CD-ROLE | SRC-P18 | IV-CD-ID | HISTORICAL_REVIEW_ONLY | [#268](https://github.com/easonliu714/event_scraper_public/issues/268) 11 歷史 REVIEW；19:00 入場／19:30 演出、850 預售／有條件 900 現場分離。 | 無新 GET；NEVER_RERUN |
| IV-CD-REFUND-HOLD | SRC-P18 | IV-CD-ROLE | HOLD | [#268](https://github.com/easonliu714/event_scraper_public/issues/268) 退款 2026/12/02 vs 2026/11/03 矛盾，且無 Ticket Session ID；正式 FIELD0。 | HARD_HOLD_NO_PUBLICATION |
| ST-AGGREGATOR-LIST | SRC-P19 | 既有前置及安全准入 | HISTORICAL_REVIEW_ONLY | [#269](https://github.com/easonliu714/event_scraper_public/issues/269) 歷史 113 anchors／24 unique articles／1 同站樣本；與 L7B 3 個 aggregator-only 候選不同。 | 無新 GET；NEVER_RERUN |
| ST-ARTICLE-IDENTITY | SRC-P19 | ST-AGGREGATOR-LIST | HISTORICAL_REVIEW_ONLY | [#269](https://github.com/easonliu714/event_scraper_public/issues/269) 同聚合站文章匹配非第一方權威；原主辦權威 0，originalOfficialUrl=null。 | 無新 GET；NEVER_RERUN |
| ST-PRIMARY-AUTHORITY-HOLD | SRC-P19 | ST-ARTICLE-IDENTITY | HOLD | [#269](https://github.com/easonliu714/event_scraper_public/issues/269) 末尾日期非官方活動日期；日期、票價 UNKNOWN；FIELD／Golden／發布 0。 | HARD_HOLD_NO_PUBLICATION |
| TN-REVIEW-IDENTITY | SRC-V-TAINEX | 既有前置及安全准入 | HISTORICAL_REVIEW_ONLY | [#270](https://github.com/easonliu714/event_scraper_public/issues/270) 既有 #217 同 ID /event/691，6 歷史 REVIEW 欄；展期非演出，主辦網址非 Ticket Session。 | 無新 GET；NEVER_RERUN |
| TN-TRANSPORT-ROBOTS-GUARD | SRC-V-TAINEX | TN-REVIEW-IDENTITY | HISTORICAL_REVIEW_ONLY | [#270](https://github.com/easonliu714/event_scraper_public/issues/270) #247 的隔離 transport/robots 政策證據；Request-rate 依既定保守間隔。 | 無新 GET；NEVER_RERUN |
| TN-NATIVE-RELEASE-HOLD | SRC-V-TAINEX | TN-TRANSPORT-ROBOTS-GUARD | HOLD | [#270](https://github.com/easonliu714/event_scraper_public/issues/270) 雙 release flags false；現行跨主機安全或既定替代准入未完成，保留歷史 422 不重試；正式 FIELD0。 | HARD_HOLD_NO_PUBLICATION |
| TICC-DETAIL-REVIEW | SRC-V-TICC | 既有前置及安全准入 | HISTORICAL_REVIEW_ONLY | [#271](https://github.com/easonliu714/event_scraper_public/issues/271) 歷史兩不同 bId：7416 大會堂泛稱寬宏演唱會；8229 TOPBS 11/14–15，rooms 101/102/105/106。 | 無新 GET；NEVER_RERUN |
| TICC-ROLE-IDENTITY-HOLD | SRC-V-TICC | TICC-DETAIL-REVIEW | HISTORICAL_REVIEW_ONLY | [#271](https://github.com/easonliu714/event_scraper_public/issues/271) 7416 無演出者及票券識別；8229 的 11/13 setup 不是會議開始；場館 detail ID／房間不等於 Ticket Session。 | 無新 GET；NEVER_RERUN |
| TICC-NATIVE-POLICY-HOLD | SRC-V-TICC | TICC-ROLE-IDENTITY-HOLD | HOLD | [#271](https://github.com/easonliu714/event_scraper_public/issues/271) 既有 robots404 已消耗、不重試；歷史 REVIEW 與離線 CI 分開，當前無新 native／正式 FIELD／Golden／發布。 | HARD_HOLD_NO_PUBLICATION |
| TMC-02BS-VENUE-IDENTITY | SRC-V-TMC | 既有前置及安全准入 | HISTORICAL_REVIEW_ONLY | [#272](https://github.com/easonliu714/event_scraper_public/issues/272) #229 的 TMC 官方歷史 LIST→小宇 宋念宇同站 DETAIL；TMC 是獨立場館來源，不從 KHAM 身分推定。 | 無新 GET；NEVER_RERUN |
| TMC-02BS-SOURCE-ROLE | SRC-V-TMC | TMC-02BS-VENUE-IDENTITY | HISTORICAL_REVIEW_ONLY | [#272](https://github.com/easonliu714/event_scraper_public/issues/272) 2026-11-07 19:30 場館演出及六個公開標價區間；公告非開賣、KHAM #04 P1DF32E2 是外部商品非 Ticket Session。 | 無新 GET；NEVER_RERUN |
| TMC-02BS-SESSION-HOLD | SRC-V-TMC | TMC-02BS-SOURCE-ROLE | HOLD | [#272](https://github.com/easonliu714/event_scraper_public/issues/272) 歷史 #216 5SOS、#222 Diana Krall 分開；#228 是 KHAM 另一側證據，非此鏈必須的開始依賴；現行 TMC 通用 native 准入、Ticket Session、正式 FIELD/發布未驗。 | HARD_HOLD_NO_PUBLICATION |

六來源增量為 18 別名、12 直接依賴；既有 158／124 局部基線獨立保留。P30-L1～L10 的現有產品父層是流程分層，跨平台證據關係不自動新增為施工前置。未驗的父層／活躍子 Gate 邊、KidsClub 固定 Source/Test/CI、各來源新准入與正式 FIELD，及 GOV02-C 實際 reader，皆不宣稱完成；全域閉環保持 HOLD。

## GOV02-B 父層與子項直接關係核對（候選、非新增 Gate）

依 [#8 固定父層原文](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L771-L816)、[架構發佈串](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L1491-L1496) 及 [既有 #267 驗收](https://github.com/easonliu714/event_scraper_public/issues/267#issuecomment-7428577414)；以下僅索引關係，不增加上表 176／136 的開始依賴。相鄰 P30 層號不構成跨所有來源的硬前置；父層隸屬、輸入憑據、實際開始依賴、結案測試分開判斷。

| 父層 | 已定位的子項或憑據 | 可證直接關係／目前限制 |
|---|---|---|
| P30-L1 | 歷史分層診斷 run 40196442965 | 原文分開診斷與品質；歷史基線不構成新來源 admission。 |
| P30-L2 | MOC-ROBOTS、MOC-ADMISSION 與 MOC-LIST-NATIVE | 前兩項工程證據不授予實機或 native scope；MOC-LIST-NATIVE 仍有 Terms／裝置／獨立收據依賴。 |
| P30-L3 | KC-CATALOG、ST-AGGREGATOR-LIST、MOC-LIST-NATIVE | 各來源分開；商品／聚合目錄不是原生活動 LIST 已驗。MOC 的明文前置為其 TOOLKIT及獨立准入，不是 KidsClub 或 StrollTimes PASS。 |
| P30-L4 | KC-IDENTITY-HOLD、TICC-DETAIL-REVIEW、MOC-DETAIL-FIELD | 同來源／同 ID 的 LIST 匹配才是新 DETAIL 的來源前提；目錄、detail id 或跨站商品不自動成場次。MOC 的既有依賴為其 LIST-NATIVE。 |
| P30-L5 | IV-CD-ROLE、TMC-02BS-SOURCE-ROLE、MOC-DETAIL-FIELD | 角色由身份憑據提供；來源衝突保持 HOLD。這些例不構成另一平台的硬前置，亦非可接受正式 FIELD。 |
| P30-L6 | G5J | #8 架構明列 R3C-O3 Golden → G5J validity；與可逆分類需求並存，沒有依號碼添加 L5 或全來源結案為硬前置。 |
| P30-L7 | R3C-O3／MOC-REVIEW-LKG | 兩者不互相取代：前者是正式 Golden 路徑的覆核，後者是同來源 DETAIL/FIELD 後隔離 REVIEW／LKG；不同 scope。 |
| P30-L8 | G5K、TPAC-PWA-PROJECTION | 明列 G5J → G5K 真實資料 UAT；既有隔離投影不替代正式 G5K，也不授權部署。 |
| P30-L9 | R3C-O3、G5J、G5K、回滾、PR review、來源及核准 | #8 原文列為發佈結案條件，不能以局部 REVIEW、過往設備 PASS 或本文件 commit 取代。LOCKED。 |
| P30-L10 | 歷史 P30-G2～G4 | 需核三 Repo 外部部署依賴、轉址、安裝與回復；#8 未在此建立 L9→L10 的全域硬邊。LOCKED。 |

KidsClub 固定定位增量：[歷史 base/draft 與紅線](https://github.com/easonliu714/event_scraper_public/blob/2f032ef5df3cab84d38b006b5be14f5b1df88e6e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1268-L1282)。已讀回歷史 draft 的 [listing](https://github.com/easonliu714/event_scraper_public/blob/26888422e48634d9729d2deea67b7996a5d1e4ee/show_news.py#L1851-L1935)、[detail 入口](https://github.com/easonliu714/event_scraper_public/blob/26888422e48634d9729d2deea67b7996a5d1e4ee/show_news.py#L465)、[共用 parser](https://github.com/easonliu714/event_scraper_public/blob/26888422e48634d9729d2deea67b7996a5d1e4ee/event_details.py#L165-L188)、[既有共用 test](https://github.com/easonliu714/event_scraper_public/blob/26888422e48634d9729d2deea67b7996a5d1e4ee/tests/test_event_details.py#L7-L44)。其 GitHub 離線 PR job 可定位，但不是隔離 SRC-P1 候選、也不證 KidsClub 專項資料或 CI。保留 #265 的課程日曆／活動身份／Golden HOLD；保留 G06–10 分母。其餘 17 個局部映射的所有動態依賴／未列活躍子項未窮舉，不能宣稱全域 PASS。

## GOV02-B 既有 17 個局部來源的直接依賴覆核（候選）

以 [GOV02-A 固定矩陣](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L352-L371) 選定 17 個來源；17 個 Issue fresh read 均 OPEN。表內箭頭只摘錄上文既定的「直接開始依賴」，不是新邊，也不是 Issue 結案條件。每行列末段最接近目前 HOLD 的顯式邊；數字含該來源較早已映射的所有局部節點與邊，不重跑老 Gate。

| 來源／固定證據 | 所有已映射節點／直接邊 | 待續的顯式直接依賴 | 新證據不應擴張的 HOLD |
|---|---|---|---|
| SRC-P01 [#251／CP 7119551438](https://github.com/easonliu714/event_scraper_public/issues/251#issuecomment-7119551438) | 3／2 | `KKTIX-CAS` → [`KKTIX-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L102) | HOLD：synthetic CAS 工程證據非合法 native raw pair；歷史 403 不是零結果。 |
| SRC-P02 [#252／CP 7163624397](https://github.com/easonliu714/event_scraper_public/issues/252#issuecomment-7163624397) | 9／8 | `ACCU-SEALED-BATCH` → [`ACCU-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L111) | HOLD：sealed batch 是工作流程；合法 archive index＋每個選中的 DETAIL 仍是 E2E 前提。 |
| SRC-P03 [#253](https://github.com/easonliu714/event_scraper_public/issues/253) | 11／4 | `TIX-NEW-SCOPE` → [`TIX-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L175)；`TIX-NATIVE-FIELD` → [`TIX-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L176) | HOLD：歷史 403／indexed 並非新來源；票種、入場與正式 FIELD 未合一。 |
| SRC-P04 [#254](https://github.com/easonliu714/event_scraper_public/issues/254) | 14／12 | `KHAM-228-SELECTION` ＋ `KHAM-229-VENUE` → [`KHAM-TMC-INDEPENDENT-AUTHORITY`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L195)；`KHAM-NEW-SCOPE` → [`KHAM-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L197)；`KHAM-NATIVE-FIELD` → [`KHAM-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L198) | HOLD：TMC 場館角色只供對照，KHAM product 非 Ticket Session；不增跨來源前置。 |
| SRC-P05 [#255](https://github.com/easonliu714/event_scraper_public/issues/255) | 7／8 | `OPENTIX-RECEIPT-LKG` ＋ `OPENTIX-RENDERED-AUTHORITY` → [`OPENTIX-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L125)；`OPENTIX-NATIVE-FIELD` ＋ `OPENTIX-DRYRUN` → [`OPENTIX-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L126) | HOLD：receipt-only、rendered REVIEW、caller dry run 各自有效，均不等於正式 FIELD。 |
| SRC-P06 [#256](https://github.com/easonliu714/event_scraper_public/issues/256) | 14／9 | `UDN-NEW-SCOPE` → [`UDN-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L219)；`UDN-NATIVE-FIELD` → [`UDN-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L220) | HOLD：退票矛盾、robots302、caller-only bridge 不構成新 native 准入。 |
| SRC-P07 [#257](https://github.com/easonliu714/event_scraper_public/issues/257) | 16／9 | `FAMI-NEW-SCOPE` → [`FAMI-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L243)；`FAMI-NATIVE-FIELD` → [`FAMI-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L244) | HOLD：歷史串接／raw-pair 工程證據並非實機 native 准入；robots MIME 未解。 |
| SRC-P08 [#258](https://github.com/easonliu714/event_scraper_public/issues/258) | 13／8 | `ERA-NEW-SCOPE` → [`ERA-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L264)；`ERA-NATIVE-FIELD` → [`ERA-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L265) | HOLD：場次表、索引及異平台節目邊不供正式價格／票券欄位。 |
| SRC-P09 [#259](https://github.com/easonliu714/event_scraper_public/issues/259) | 13／7 | `TIXFUN-NEW-SCOPE` → [`TIXFUN-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L285)；`TIXFUN-NATIVE-FIELD` → [`TIXFUN-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L286) | HOLD：已 INDEXED／具 adapter 不會解除延期、robots302 或新 native scope。 |
| SRC-P10 [#260](https://github.com/easonliu714/event_scraper_public/issues/260) | 7／4 | `EG-BF-DETAIL` → [`EG-NATIVE-FIELD-HOLD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L298)；`EG-BX-ROLE` → [`EG-BX-STATUS-HOLD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L309) | HOLD：G01/G02 NEVER_RERUN；原生標題歧義與 indexed 票況衝突分開。 |
| SRC-P11 [#261](https://github.com/easonliu714/event_scraper_public/issues/261) | 3／2 | `BC-P12-UAT` → [`BC-P12-FIELD-HOLD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L319)；`BC-P12-FIELD-HOLD` → [`BC-P13-CANDIDATE`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L320) | HOLD：G03 NEVER_RERUN；Android 歷史候選 PASS 不接受 UNKNOWN 日期及衝突場地。 |
| SRC-P12 [#262](https://github.com/easonliu714/event_scraper_public/issues/262) | 23／31 | `IBON-NEW-SCOPE` → [`IBON-NATIVE-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L156)；`IBON-NATIVE-FIELD` → [`IBON-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L157) | HOLD：兩次不同歷史樣本、索引、份數／活動角色不推定正式欄位或新准入。 |
| SRC-P13 [#263](https://github.com/easonliu714/event_scraper_public/issues/263) | 3／2 | `HS-REVIEW-LKG` → [`HS-FIELD-HOLD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L331) | HOLD：G04 NEVER_RERUN；path hash 與 REVIEW LKG 非官方 Event ID／正式 FIELD。 |
| SRC-P14 [#264](https://github.com/easonliu714/event_scraper_public/issues/264) | 3／2 | `SS-SECOND-UUID` → [`SS-HEADING-HOLD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L341)；`SS-HEADING-HOLD` → [`SS-SEO-FALLBACK`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L342) | HOLD：G05 NEVER_RERUN；SEO 離線 fallback 非獲驗 native SEO；既有 grant 已消耗。 |
| SRC-P16 [#266／CP 7279695809](https://github.com/easonliu714/event_scraper_public/issues/266#issuecomment-7279695809) | 6／5 | `TWTC-RETIRE` → [`TWTC-NEW-SCOPE`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L90)；`TWTC-NEW-SCOPE` → [`TWTC-FIELD-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L91) | HOLD：robots404 是 consumed outcome；舊證據／grant 均不重用，未獲新 scope。 |
| SRC-P17 [#267／CP 7428577414](https://github.com/easonliu714/event_scraper_public/issues/267#issuecomment-7428577414) | 7／6 | `MOC-TOOLKIT` → [`MOC-LIST-NATIVE`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L66)；`MOC-LIST-NATIVE` → [`MOC-DETAIL-FIELD`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L67)；`MOC-DETAIL-FIELD` → [`MOC-REVIEW-LKG`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L68) | HOLD：離線 wrapper PASS；Terms、Android no-GET 與獨立 native scope 仍 HOLD。 |
| SRC-V-TPAC [#250／CP 7248677770](https://github.com/easonliu714/event_scraper_public/issues/250#issuecomment-7248677770) | 6／5 | `TPAC-NATIVE-RENEWAL` ＋ `TPAC-PWA-PROJECTION` → [`TPAC-PUBLISH`](https://github.com/easonliu714/event_scraper_public/blob/d37eb669c9a549c4971851716b165a80b6bb4160/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L85) | HOLD：歷史封存內容和投影不會解除 native renewal 或正式發佈；35 個 DETAIL 未驗。 |

- 23 個 Source ID、10 個 P30 父層 ID、176 個已映射別名及 136 條顯式邊：均可定位；拒絕重複、缺引用及循環。本輪 17 個局部來源為 158／124，另六來源為 18／12，原分母皆保留。這是**候選文件宣告的範圍**，不是自動發現所有執行期子項。
- 不把同時位於一條歷史線的 PR、parent stage 或另一來源的角色證據當成強制前置。尚無可列舉完整的活躍子項／外部讀取器清單；實際未列依賴保持 HOLD，不把已列範圍當全域 PASS。G01～05 不重做；G06～10 不結案或重算。
- 不在本表建立授權。KidsClub 隔離 SRC-P1 與專項證據仍 HOLD；KKTIX／ACCUPASS 無合法完整資料對不得推進 FIELD；TWTC grant 不重用；CKSMH Terms／Android 與 TPAC 新 native scope 未完成。

## GOV02-C 實際 Reader 首批證據（候選）

固定 Source main 補點、#247/#249 仍開啟的 Draft、Preview/ShowNews main，共新增 29 個 repo/ref/path 的有界檢查，不重跑既有 36。Architecture 記每一版本及真實讀取路徑：正式 PWA data/status，#249 同源可選 telemetry，#247 隔離 REVIEW/LKG，Preview 相對 fixture，ShowNews 自有推播 API 與 log。
- #249 以既有正式 data/status 在記憶體測試：1 筆、HOLD、無 lastSuccess；刪除／替換 governance metadata 不改該摘要；兩組錯型拒絕。正式 blob 原值不動，不能從此推定所有 reader、章節、外部部署或 runtime 行為相容。
- GOV02-B 的候選宣告圖 23／10／176／136 與 [B 審核 Checkpoint](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7572444721) 保留；未列 runtime 邊、KidsClub 隔離候選／專項 CI 不冒稱結案。GOV02-C 續查實際 schema 與動態讀取器，候選不切換現行權威。

## GOV02-C 正式雙讀取器契約覆核（候選）

- [正式活動頁](https://github.com/easonliu714/event_scraper_public/blob/4d207948526cd6a6e8ecd79ecd1251dcf44b31e8/docs/index.html#L476-L530) 與 [平台工程狀態頁](https://github.com/easonliu714/event_scraper_public/blob/4d207948526cd6a6e8ecd79ecd1251dcf44b31e8/docs/platform-status.html#L145-L156) 各讀一個同源 JSON，在該兩個載入路徑沒有讀治理 Markdown 或章節。狀態檔的 `sourceAuthority.governanceDocuments` 是現行指標，不是頁面渲染輸入；既有固定治理指標與兩份檔案路徑均保留。
- 離線以 main 固定 JSON 重放活動載入／搜尋及狀態頁 JS；13 項有界檢查符合預期（含非陣列、搜尋缺 title、錯 kind／平台數／發布狀態、近期摘要數目改動、缺巢狀 baseline 的負例）。這是 repo 所見的契約，不是實際部署、瀏覽器或外部讀取器驗收。
- GOV02-B 未列動態關係與 KidsClub 歷史專項證據，GOV02-C 未列 workflow／外部讀者／部署章節消費者，均保持 HOLD。可並行準備 GOV02-D 的兩份內嵌精簡索引草案，歷史原文與現行 #8 權威不動。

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

## GOV02-D｜Roadmap 精簡索引草案

> 僅供評估的附錄，不是現行權威、不創建新交易入口、不改正式文件路徑。以最新 #8 與 Owner 工單為準；固定 SHA 是證據定位，不是下輪 HEAD。

1. **唯一入口。** 先讀 #273 最新 HEAD、Checkpoint、停止條件與 #8 最新權威；依前輪實證續作，不重複已存在的產物。現行候選分支只寫雙 MD，前置確認無競寫，預期父 HEAD 非 force 推進，遠端讀回兩檔與留言。#8 獨立運作，禁止覆蓋；不存在原子 Lease。
2. **進度與驗收。** GOV-01 已限定範圍 PASS，GOV02-A 與 G01～G05 已結案不得重做；既有 G06～G10 的分母、舊失敗、DoD 保留，不因索引而結案。GOV02-B 的 23 來源＋10 父項、聲明圖 176 節點／136 邊是已知範圍；KidsClub 專項證據及未列 runtime 邊保持 HOLD。GOV02-C 已核固定正式雙頁與部分候選讀者；完整 workflow、外部、部署與章節使用仍 HOLD。D 只驗精簡索引與可逆性；E 核兩檔一致、回滾、未解清單及新版指令。GOV03 必須另有 Owner 明示授權；其後驗真實交易、跨對話恢復及連續 24 小時效益，前一項未達成不得聲稱後一項已驗。
3. **最小路徑。** 進產品前讀 [CURRENT 原定位](https://github.com/easonliu714/event_scraper_public/blob/83738b31800f0a2ac68f332b6150488177c19f71/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5-L10)；工程從 [Checkpoint 7574667627](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7574667627) 與更新的 #273 最新 Checkpoint 接手。只取本輪 Source／Test／CI/證據與所涉 Gate，既有 [23 來源矩陣](https://github.com/easonliu714/event_scraper_public/blob/83738b31800f0a2ac68f332b6150488177c19f71/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L346-L377)、[B/C 讀回段](https://github.com/easonliu714/event_scraper_public/blob/83738b31800f0a2ac68f332b6150488177c19f71/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L379-L464) 按需讀，不把整份歷史載入。#247 最新 OWNER_DIRECT 隔離工程 PASS／#270 仍 OPEN，僅 [新 #8 產品證據](https://github.com/easonliu714/event_scraper_public/blob/1cb54cb17d061b7ee239c11e7f6cc90e1e51171e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L5393-L5397)；不算 Dot 成果，不再跑該批 CI。
4. **安全邊界。** NEVER_RERUN、HARD_HOLD_NO_PUBLICATION；#267 Linux 工程 scoped PASS，Terms／Android HOLD。歷史 Android PASS、Golden、原始失敗與已消耗授權保留。401／403／429 STOP，5xx／timeout／redirect HOLD；新來源不能以舊授權、CI 或 REVIEW 替代正式准入。不改 main、merge、正式 JSON、Golden、CI、部署或外部副作用，不做官方 GET、Claim/grant，權威不切換。

**還原鍵**：[原始 Roadmap](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1-L5360) Blob `a8887cdd1580da92bbb45d09b99cdef1969acc67`；[本次候選的原文基底](https://github.com/easonliu714/event_scraper_public/blob/83738b31800f0a2ac68f332b6150488177c19f71/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1-L489) Blob `dd01e0ab0c2579ac224822976e62496f40b8b0a1`；[#8 當時全檔](https://github.com/easonliu714/event_scraper_public/blob/1cb54cb17d061b7ee239c11e7f6cc90e1e51171e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1-L5397) Blob `4ebdba91761f144d948bbf0e9e543745c7ff698b`。[941 筆定位索引](https://github.com/easonliu714/event_scraper_public/blob/384cca98c82643805601c18f8e4ec29a75668d06/governance/archive/EVENTRADAR_CANONICAL_LOCATOR_a9a0839.json) 按原標題找原 commit／path／range；欲還原全檔讀確切 commit/path 並比 Git Blob，不用複製渲染後的網頁文字。同批提供 Architecture 索引，保持同一入口。

## GOV02-E｜整體遷移驗收記錄（候選，整體 HOLD）

| 檢核 | 已讀回的具體證據 | 界線 |
|---|---|---|
| A 對照 | [7569479332](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7569479332)；23 來源矩陣及唯一來源入口 | 保留既有 CLOSE，不重跑。 |
| B 依賴 | [7569942156](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7569942156)、[7571275082](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7571275082)、[7572444721](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7572444721)；六來源、10 父項、17 舊來源分冊，已知圖 176/136 | KidsClub 專項及未列動態依賴 HOLD；G06～10 原 DoD、失敗與分母不變。 |
| C 讀取 | [7573643202](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7573643202)、[7574667627](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7574667627)；正式兩頁 13 項離線驗證，本輪追加 Source main 13 個已登記流程和一個備份的直接對照 | 已登記 active 不等於有 run，不涵蓋間接腳本、外部讀者或部署。 |
| D 索引 | [7575650370](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7575650370)；[Roadmap](https://github.com/easonliu714/event_scraper_public/blob/c4fabb9701686af92eff627f9288d47eeb830bda/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L491-L500)、[Architecture](https://github.com/easonliu714/event_scraper_public/blob/c4fabb9701686af92eff627f9288d47eeb830bda/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L214-L223)；只增附件、無刪減 | 只讀兩索引合計 5,459 字元／7,719 bytes，未計後續 Source/Test/CI，不是 token 成本。 |

- 組合核對：從 A CLOSE 到 D HEAD 的 GitHub compare 6 個提交、僅雙 MD、+163／-0。D 兩段從完整讀回檔位元內容逆移除後與 C 雙 Blob 的完整內容相等；本輪只追加 A–D 追溯與待決，不做遠端 ref 回滾。若無法獨立證明預期父 HEAD 與精確雙檔差異，不進行寫入；對正式資料／權威不作變更。
- **待決 1｜讀取邊界**：先由 Dot 續查已登記流程的具名本地腳本和 Reader 呼叫、#247 最新固定提交的變動，並查能讀的 Preview／ShowNews 工作流。若有只能由 Owner 提供的外部／已部署讀者，需確切 repo/ref/path 或既有讀回證據；未知消費者不換成 PASS。
- **待決 2｜歷史與索引**：目前只交付同檔附錄，不需要核准。若將來要替換正文或搬遷，須先提供兩檔逐段保留／遷移表、歷史固定 locator、已驗讀取器及可精確逆轉的 patch，再由 Owner 核准具體變更。不得把 D 的讀取節省當成已縮短正式檔案。
- **待決 3｜GOV03**：在 B/C/E 前提可驗收後，另取得明示授權，指定採用的指令版本、雙候選 exact HEAD、目標設定與回滾來源；不合併、不變更 #8、main、正式 JSON 或發布。GOV04 真實交易、GOV05 獨立跨對話接手、GOV06 連續 24 小時不提前計 PASS。

## GOV02-E｜間接讀取器收斂與殘餘範圍（候選）

- 本輪補查 Source main 13 個具名依賴、#247 新兩個變動、ShowNews 兩個啟動檔，共 17 個新固定 repo/ref/path；未發現治理 Markdown 或章節的直接字面引用。Source P29 工作流程 active，但是其期望的五個歷史路徑不在固定 main；不能拿 main 代替歷史 Draft。Preview 固定 main 僅一個 workflow 定義，查得 active；ShowNews 固定 root 沒有 `.github`，且 Procfile 只指向既有 app。這些不是部署證明。
- [#247 最新](https://github.com/easonliu714/event_scraper_public/commit/df39dd474c774a51654ba695c28617c6fdb122b2) 的既有工程驗收及雙檔證據由 Owner 交付，保留 [#270 仍 OPEN](https://github.com/easonliu714/event_scraper_public/issues/270#issuecomment-7574966722)；不計 Dot 產品施工、不重跑 CI、不推進來源授權。正式資料、發布及治理維持原狀。
- [KidsClub #265](https://github.com/easonliu714/event_scraper_public/issues/265) 仍 OPEN：歷史 HTTP200、無固定 SOURCE_READY 驗證路徑。保留已定位的歷史 Draft，不把 P29 共用離線 CI、Source Gate 或歷史 Android 轉成 KidsClub 專項證據。下輪只查可存取既有 Android 隔離候選／歷史證據的精確 ref，不能補猜、不新抓來源。
- 目前可精確指出未解：未知外部讀取器與部署配置、工作流外部 Actions／artifact 執行期內容、B 未完整活躍邊界。沒有對應存在或不使用的證據時維持 HOLD；下一步先收斂可由既有 GitHub 歷史查證的剩餘項，不申請啟用 GOV03。

## GOV02-B／E｜KidsClub 歷史證據與驗收缺口（候選）

- 按 [#8 Roadmap](https://github.com/easonliu714/event_scraper_public/blob/1cb54cb17d061b7ee239c11e7f6cc90e1e51171e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1268-L1284) 與 [Arch](https://github.com/easonliu714/event_scraper_public/blob/1cb54cb17d061b7ee239c11e7f6cc90e1e51171e/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L2034-L2056)，SRC-P1 當年的 Termux PASS 僅是兩份隔離候選建立、共用 G5H／detail 測試發現、獨立重算及正式工作樹未變；適用多來源，不是 KidsClub 專項欄位／上線 PASS。後來的 [SRC-P3](https://github.com/easonliu714/event_scraper_public/blob/1cb54cb17d061b7ee239c11e7f6cc90e1e51171e/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1297-L1307) 證據把既有列表的 12 張商品卡定位為歷史目錄；課程日曆和活動身份仍缺正式證據。
- [#1 Draft](https://github.com/easonliu714/event_scraper_public/pull/1) 仍在 `26888422e48634d9729d2deea67b7996a5d1e4ee`，原 Draft、現行 #8、原始 archive pinned commit 三個 `candidate_source/` 均 404；既有 [離線歷史 Run 39954059586](https://github.com/easonliu714/event_scraper_public/actions/runs/39954059586) artifact 列表目前為空。原封存只含治理 locator／固定指令／Writer prompt。這不是證據從未存在，也不撤銷歷史 Android PASS；不能把後續 SRC-P10 的整合 SHA 當作 SRC-P1 的 bytes。
- **具體待補**：原 SRC-P1 封存 ZIP／manifest 或可讀固定 commit/path/Blob，加上對應的 KidsClub 專項測試紀錄（若當時另有），只做既有材料讀回，不重跑、不新增正式 GET。若資料已不可得，Owner 可決定把無法回復的證據範圍明文保留為例外 HOLD，再另議遷移驗收邊界；例外不等於補驗或啟用批准。[#265](https://github.com/easonliu714/event_scraper_public/issues/265) 維持 OPEN，沒有 SOURCE_READY 證據。
- **部署 Reader 剩餘證據**：提供部署所用的 repo/ref/path 或現有 manifest／執行讀回，並列外部讀取者（若存在）及讀文檔或僅讀 metadata／JSON 的界線；不需要帳密、網路請求、部署或改檔。未提供前 GOV02-E 整體不結案、GOV03 不啟用。

## GOV02-E｜有限範圍驗收提案（待 Owner 審閱；不是全域 PASS）

| 審閱面 | 建議認列 | 不認列／後續 |
|---|---|---|
| 歷史保全 | 保留既有 [SRC-P1 Android PASS](https://github.com/easonliu714/event_scraper_public/blob/a9a0839c7cb10aa97a4555ca587473de831174d2/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L1268-L1291)，範圍是隔離候選建立、共用測試發現、重算、正式工作樹未變；保留 A CLOSE、G01～05 和原 G06～10 DoD／分母。 | 原候選 bytes、KidsClub 專項測試及課程日曆/欄位真值保持 HOLD；[#265](https://github.com/easonliu714/event_scraper_public/issues/265) OPEN。不得從歷史樣本推論 SOURCE_READY。 |
| 已知正式 Reader | 固定 [main 4d20794](https://github.com/easonliu714/event_scraper_public/commit/4d207948526cd6a6e8ecd79ecd1251dcf44b31e8)、Pages Run 42494130888 的 `./docs`、Build／Deploy／Report SUCCESS 與所見兩頁＋manifest，可認列「該固定部署鏈與已知 UI 契約」；兩治理文件確有封裝、不是這兩頁渲染輸入。 | 最新 live HTTP、歷史 Artifact ZIP bytes、未列外部讀者仍 UNVERIFIED；不能宣稱全域相容、重新部署或已生效。 |
| 歷史定位／URL | 方案僅在 #273 同兩路徑追加；保留既有路徑、歷史正文及 anchor 行號、固定 commit/path/range/Blob 和 941 原定位。既有正式 URL 原封不動；精簡索引可直接取既定行段，反向可精確復原。 | 不從靜態檢查推論可移動、刪除文件或調整外部連結；未來若變更外部 URL，先有相容設計與成功讀回、獨立批准。 |
| 主線差異 | [#8 f9dee8e](https://github.com/easonliu714/event_scraper_public/commit/f9dee8eb87998a965cd02ec73041f19fa7fb6f08) 的 [#249 `91c90e4`](https://github.com/easonliu714/event_scraper_public/commit/91c90e4248d821f3a5eeae43cc456e6fdc1dc7fa)／[CI 48535052228](https://github.com/easonliu714/event_scraper_public/actions/runs/48535052228) 接受範圍為 OWNER_DIRECT 的只讀 freshness 補強，不計 Dot 推進。 | #249 仍 Draft；正式 Pages 不因此納入它。#248、#267 Terms/Android 與 #270 既有 HOLD 不因治理遷移消失。 |

原 Toolkit 身分來自 Owner 提供的 2026-10-24 歷史交付記錄：`EventRadar_SRC_P1_Acquisition_Quality_V100_20261024.zip`，歷史 SHA256 `1a40cb38e2acb2f5df8ef5c04900ddca3513dd77b36345907cb5ff0876663d5a`；Termux `~/eventradar_toolkit/gates/eventradar_src_p1_acquisition_v100/`，候選 `evidence/source_patch_candidate_v100/`。**未回收 ZIP／manifest 原件，非本輪雜湊驗證**。凍結 KidsClub 123 筆欄位存在率 Date 0、Location 0、Price 123、Description 118（分母各 123），非欄位真值。歷史 P2/P3 LIST HTTP200、12 張目錄商品卡僅是樣本；一次性 Ledger 已消耗，NEVER_RERUN。

**審閱決策**：可明示接受上述可核實的有限範圍，同時保留具名殘缺；若不接受則保持原 GOV02-E HOLD。通過也不等於全域 GOV-02 PASS、#265 結案或授權 GOV03。下一步只按 Owner 回覆與具名新證據續作，不追找同一遺失檔，不寫 #8／main、不 Merge、不 Deploy、不發布；HARD_HOLD_NO_PUBLICATION。

## GOV03｜啟用審閱與最小工作集（候選，不生效）

**方案**：取 Architecture 附錄中完整 V2.0 Markdown（5963 Unicode 字元、11619 UTF-8 bytes），以核准時的雙候選 HEAD 固定其兩個索引切片（Roadmap L491–500、Architecture L214–223）及相應 Blob。原文、941 locator、既有 URL/anchor 不刪不搬。原權威 [#8 exact `f9dee8e`](https://github.com/easonliu714/event_scraper_public/commit/f9dee8eb87998a965cd02ec73041f19fa7fb6f08)；核對上一權威 `1cb54cb` 到本權威雙檔各追加 6 行，#249 範圍與既有正式 Pages 已於 GOV02-E 分別留存。若 Owner 審閱後基底再前進，先列新差異並確認是否仍涵蓋擬核准內容。

**一次性啟用請求的精確範圍**：只替換該 EventRadar 專案的「專案固定指令」可見本文，並在該同一設定以唯讀指定核准的雙候選索引快照；#8 仍是正式治理依據，本案不切換 GitHub 正式權威。執行前保存當時設定的完整原文與驗證雜湊、目標專案 ID、候選 SHA/Blob/版次，核設定可獨立讀回；若沒有受支援的專案設定寫入工具，由 Owner 在該專案貼上 MD，我只核對結果。不要誤貼 Dot 的長期自訂指令或編輯排程當作專案啟用。不包含 merge、搬檔、CI／產品寫入、部署、發佈、歷史補證或啟動第二 Writer。

**驗收／回滾**：明示核准前不動設定；核准後讀回 exact 貼上內容、專案識別與指令摘要雜湊，並在新對話只讀演練鎖定雙索引、源證據、HOLD 和安全保護。內容不符、權威漂移、Writer 不唯一或不能讀回即 HOLD。回滾用啟用前保存的實際專案指令全文與相同設定位置，另行授權後替換、重算、讀回；固定 V1.3 是歷史比較及備援，不冒稱是目前專案設定匯出的原位元。候選回滾只在草稿分支按預期父 SHA 做新的精確逆向提交，不 force 或改 #8。若 Owner 將來要讓 #273 取代 #8，該決策不在本案範圍。

### GOV04 候選環境：最小工作集測量

- 實際各做一次：兩索引 [Roadmap L491–500](https://github.com/easonliu714/event_scraper_public/blob/cf1ac93ae8495ca2dd3d0c04b9df0d32800677aa/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L491-L500)、[Architecture L214–223](https://github.com/easonliu714/event_scraper_public/blob/cf1ac93ae8495ca2dd3d0c04b9df0d32800677aa/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L214-L223)，上游 [#8 變動定位](https://github.com/easonliu714/event_scraper_public/blob/f9dee8eb87998a965cd02ec73041f19fa7fb6f08/docs/UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#L10184-L10188)，[Source L78–110](https://github.com/easonliu714/event_scraper_public/blob/91c90e4248d821f3a5eeae43cc456e6fdc1dc7fa/docs/pwa-freshness.js#L78-L110)，[Test L84–114](https://github.com/easonliu714/event_scraper_public/blob/91c90e4248d821f3a5eeae43cc456e6fdc1dc7fa/tests/p30/test_pwa_readonly_freshness.js#L84-L114)，[CI job steps](https://github.com/easonliu714/event_scraper_public/actions/runs/48535052228/job/149112082392)、[限定驗收 CP](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7585253875)。合計 7 次 connector 讀取；五段文字 9,462 字元／12,144 bytes，另 CP 正文 1,475／1,475，CI 精簡 step 陣列序列化 390／390，合計 11,327 字元／14,009 bytes。這是工具端回傳的選定內容，不是 token 成本，未計 metadata envelope、額外 Fresh Read、完整候選編輯及寫回呼叫，不等於正式產品交易。
- 實質交付是本輪僅雙 MD 的可還原候選交易及獨立 readback。Source/Test/CI 是既有 OWNER_DIRECT 結果，不重跑也不計為本輪產品交付；正式啟用後的 Source/Test 修補及 exact-head CI 另驗。

### GOV05／06 候選 Snapshot（等下一輪從遠端續作）

| 欄位 | 本次可恢復狀態 |
|---|---|
| active_authority／candidate | `f9dee8e…` 的 #8 保留；候選父 SHA `cf1ac93ae8495ca2dd3d0c04b9df0d32800677aa`，最新候選 HEAD/Blob 取本輪收訖 Checkpoint，不使用舊父覆蓋。 |
| Source／Preview／ShowNews refs | 既有固定讀取基線 `4d20794…`／`03e515d…`／`85fed3e…`，每輪先核最新 refs；#249 `91c90e4248d821f3a5eeae43cc456e6fdc1dc7fa` 是已驗 Draft 不是部署。 |
| verified／holds | GOV01 scoped、GOV02-A CLOSE、GOV02-E OWNER_ACCEPTED_BOUNDED_SCOPE_ONLY；原 ZIP/KidsClub #265、外部與動態 Reader、live HTTP、歷史 Pages ZIP 未驗；#267 Terms/Android、#270 來源亦照舊。 |
| resume | 下一個獨立執行輪從最新 #273 HEAD＋收訖 Checkpoint 找本 Snapshot；由 Architecture 精確行段抽取 Markdown 並比雜湊及字數，再產出可查驗的 GOV06 序列帳。只認「新執行真實從遠端恢復」；未證獨立對話則分開記。 |
| evidence window | 起點 12/10 01:02:40 UTC 第一個已驗自主交易；連續 24 小時分開列預定時刻、真實啟動／結果、具名產物、可驗恢復、阻塞、漏觸發、未知及人工。只有時刻或只讀不算交付。Run ID 未給填 null，不把「查不到」當未觸發，不把本輪與 #8 的直接提交混進排程分子。 |

GOV03 正式啟用待 Owner 決策，不因候選實測而提前認列 GOV03～GOV06。

## GOV06｜首段排程序列帳（24 小時驗收尚未完成）

UTC 2026-12-10 01:02:40 起至 2026-12-11 01:02:40 前，24 個預定小時槽。本輪是 13:02:40 槽。下列依 GitHub Checkpoint、每個父/子 compare、已觀測觸發及可取得的 Run 資料分層記錄。`run_id=null` 只表示平台未提供比對用 ID；本 Dot 歷史清單空白且服務註明可能省略成功執行，不可當成漏觸發證據。

| 預定 UTC | 遠端證據 | CP 建立 UTC | 施工結果 |
|---|---|---|---|
| 01:02:40 | [7571275082](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7571275082)／`d37eb66` | 01:05:49 | 10 父層 crosswalk 與固定 KidsClub 歷史 |
| 02:02:40 | [7572444721](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7572444721)／`ec51449` | 02:07:04 | 17 既有來源直接依賴 |
| 03:02:40 | [7573643202](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7573643202)／`a4a49b6` | 03:11:22 | 首批 readers 與固定契約 |
| 04:02:40 | [7574667627](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7574667627)／`83738b3` | 04:07:52 | 正式兩頁離線契約 |
| 05:02:40 | [7575650370](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7575650370)／`c4fabb9` | 05:02:40 | 雙索引與反向還原 |
| 06:02:40 | [7576817839](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7576817839)／`5b3bcfb` | 06:03:26 | 驗收整合及 main 工作流 |
| 07:02:40 | [7578090471](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7578090471)／`7fb9029` | 07:01:42 | 間接讀取與外部證據界線；CP 時間衝突 |
| 08:02:40 | [7579543497](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7579543497)／`c2e2d4e` | 08:08:59 | 精確缺口與安全阻塞；提交後遇合法阻塞 |
| 09:02:40、10:02:40、11:02:40 | 已觀測三次觸發；遠端仍在 08:02:40 的阻塞 CP | — | 等具體 Owner 證據或限定驗收，無合法替代寫入；不重複留言。 |
| 12:02:40 | 已觀測觸發；限定驗收 CP [7585253875](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7585253875) 是 OWNER_DIRECT | — | 當輪仍無 GOV03 啟用或新候選施工範圍；正式啟用 HOLD。稍後收到續作明示授權。 |
| 13:02:40 | 本輪從遠端 Snapshot 繼續，收訖 CP 保存 HEAD/雙 Blob | 見收訖 CP | 候選 GOV05 跨輪恢復與 GOV06 帳表的首次工程產物；不等於正式切換。 |
| 14:02:40–隔日 00:02:40 | 尚未到期的 11 槽 | — | 未計入實際結果；下一輪只記真實產物或合法阻塞，並分列未觸發與證據 UNKNOWN。 |

前 8 筆有真實雙 MD 的向前提交，全數獨立 compare 為 ahead 1、behind 0、精確父及兩檔；其中 07:02:40 這筆發布時刻和 CP 建立時間相差 −58 秒，**時槽歸因未驗**，保留真實 commit 不計在保守已核時序的分子。05:02:40 同秒，不推論耗時。至 12:02:40 止 8 個帶自主標籤的實質產物（7 時序一致、1 矛盾待查），4 次已觀測且無對應新寫入的合法阻塞，已證漏觸發 0、平台 Run ID 全未回傳。13:02:40 由本輪最終讀回另計。24 小時推進率與無重做／越權結論尚不結案；有可施工／未知之分母要列，不把缺紀錄改記未觸發。

人工分帳：[7585072344](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7585072344) 限定方案、[7585253875](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7585253875) Owner 限定決策與 [7585482548](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7585482548) 候選準備均不列排程分子；另列 #8 主線 OWNER_DIRECT。未見需要 Owner 重複提供同一交接；Owner 實質授權、決策、施工要求和「催促」分開，不斷言完整私聊統計。GOV05 本輪只有一次可驗的跨執行輪續作樣本，非未知中斷的恢復率。

## GOV04 bootstrap

- **現行權威**：先確認 [#8](https://github.com/easonliu714/event_scraper_public/pull/8) 當下 HEAD；本輪為 `f9dee8eb87998a965cd02ec73041f19fa7fb6f08`。 [GOV03 設定讀回](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7590875828) 只啟用固定指令，沒有更換正式權威。 #273 是既有候選交易，交接從 [冷啟動確認](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7590488227) 進入；可依 [Snapshot L555–566](https://github.com/easonliu714/event_scraper_public/blob/585c82d0abad31fa1165d3bd206bf95d810c256b/docs/ROADMAP_PR_ISSUE_CLOSURE_AUDIT.md#L555-L566) 恢復。
- **只定位實質工件**：讀 #273 當下 HEAD、最新 Owner/STOP、收訖與稽核各自最後一筆。從最近討論頁向前查，尚缺 Owner 或收訖才擴大；亦可從已知 HEAD 的時間縮小查找，不把查詢下界當作完整 STOP 保證。不以最新留言時間、PR 底稿的 base 或歷史 CURRENT 取代實際 HEAD。收訖與候選 HEAD／雙檔 Blob 必須一致；遇只有 detached commit 先查遠端 HEAD，稽核文字不代替交易。
- **GOV04 啟用後實測成本**：同一有界工作集含雙索引、#8 差異、Source、Test、既有 CI、GOV03 收訖，7 次成功選讀，共 11,551 Unicode 字元／14,235 UTF-8 bytes（CI 以精簡 step 名稱及結果序列化），另有 1 次 CI 參數前置拒絕，不算成功讀取。另做一次有界討論查詢，5 則正文 8,255 字元／8,259 bytes；介面 metadata、完整檔 patch、前置安全檢查與寫入不在上述分母。對照無歷史上下文的獨立輪讀全討論 157,036 個正文字元，不將不同時間截面的留言量稱為 CI 或產品效率。
- [Architecture 對照](UI_API_DB_FEATURE_ARCHITECTURE_TREE.md#gov04-bootstrap) 保留本輪 Source／Test／CI 固定切片。本輪工程件僅為兩份遷移候選的有界定位入口；不改產品 Source 或正式資料，不重跑 #249 CI，不解除 GOV02-E 或 Android／外部 Reader HOLD。正式產品施工仍待獨立授權及真實工程驗收。

### GOV05｜啟用後跨輪收訖與可恢復狀態

16:02:40 UTC 真實排程從 [GOV04 收訖 7590992204](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7590992204) 恢復，起點是遠端 `83394f6a06b47b9a8fee0416e3d946cd349113ff`。既有 GOV03 設定、GOV04 候選工作集與兩份 Blob 已存在，全部沿用。固定兩個 `#gov04-bootstrap` 切片、六筆精確留言與 V2.0 預期行段共 9 次選讀、17,963 字元／24,709 bytes；不含 metadata、額外安全確認、完整檔寫回。不再載入完整討論或重跑既有測試。

| 驗證範圍 | 可重複判定 |
|---|---|
| 設定收訖／工作收訖 | 7590875828 只認列設定啟用；7590992204 精確匹配現行候選 HEAD，才作啟用後工程接點。 |
| 待寫／較舊／稽核 | 7590970310 是 detached，不能當已推進；7587068846 是較舊實證；7588510107、7590488227 是量測或唯讀稽核，不改工程接點。 |
| 分離正式權威 | 另讀 #8，仍為 `f9dee8eb87998a965cd02ec73041f19fa7fb6f08`；不得以 #273 指令、PR base 或歸因稽核替代。 |

本輪完成真實 post-activation 候選跨輪恢復。後續從本輪最終獨立讀回接續 24 小時驗收（UTC 12/11 01:02:40 後才定稿）；區分候選輸出、合法 HOLD、未知／未觸發及 OWNER_DIRECT。不把新排程當成已驗正式產品或新專案對話；無可驗中斷樣本不虛報 100%。公開帳依 [7588510107 時序修正](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7588510107) 排除缺乏配對的 05／06／07 槽，保留三個實際提交。未變更先前 #265、Reader、Android 及禁止發布狀態。

## GOV06｜首個 24 小時窗核算：限定實證，整體 HOLD

觀察區間為 UTC 2026-12-10 01:02:40（含）至 2026-12-11 01:02:40（不含），台灣 12/10 09:02:40 至 12/11 09:02:40。結算輪不計入此窗。候選 HEAD、正式 #8 與單一 Writer 的狀態於結算時重新讀取；此為證據結算，不是正式治理切換。

| 預定 UTC 時槽 | 數量 | 可驗材料／歸類 |
|---|---:|---|
| 01、02、03、04、08、13、16 | 7 | 實質提交，第一筆和最終收訖與時間標籤相容；08 實質寫入後有合法 HOLD。沒有平台 Run ID。 |
| 05、06、07 | 3 | 實質提交保留；第一則服務端留言分別早 84／31／172 秒，[時序補正](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7588510107)。真實早觸發在別輪可見，但不能反推這三輪歸因已驗，不計保守分子。 |
| 09～12 | 4 | 已觀測的合法阻塞，候選等證據／限定驗收與後續授權；未建重複提交。 |
| 14、15 | 2 | 已觀測，分別是時序稽核與獨立唯讀冷讀；有稽核紀錄，未產生工程 commit。 |
| 17～23、次日 00 | 8 | 已觀測，候選續作已完成且無可施工的已授權產品操作；做時窗／安全／範圍量測，不冒稱工程交付。 |

24 個預定時槽：01–08 有標籤／工程收訖，09–00 有真實觸發觀測；可證漏觸發 0，**不等於平台 Run ID 核實 24/24**。成功歷史列表可省略，視服務證據缺漏或早觸發為待證，不回填 Run ID。10 筆實質自主標籤候選提交；保守可相容為 7/10（70%，分母僅為可識別的 10 個已產出工程槽）。10/24 是全窗產物占比，不是可施工推進率。尚無獨立完整的機會清冊和可歸因分子，不宣稱正式 100% 推進。[13 UTC 接續](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7587068846) 與 [16 UTC 啟用後接續](https://github.com/easonliu714/event_scraper_public/pull/273#issuecomment-7592268424) 是可驗跨輪恢復 2/2；故障中斷後恢復、正式新 Project 對話和產品實際交易為未驗，不先報全域通過。

**邊界與人工分帳**：13 個相鄰父子行為（從交接後父 `b4b5093` 起）分別獨立比較，均 ahead 1／behind 0 且只改許可的兩份 MD。可見範圍未發現重做已驗 Gate、虛報 Gate PASS 或越權（各 0；05–07 時序判定已補正，不藏原資料；不是不可觀測環境全量稽核）。3 筆 OWNER_DIRECT 候選交易另列；限定驗收決策、一次性專案設定核准及登入協作另列，不算「催促」或自主工程分子；不宣告不同對話中完全沒有介入。#8 的產品新增記錄只作上游證據。

**狀態**：GOV01 scoped PASS；GOV02-E 限定接受且具名 HOLD 不關閉；GOV03 專案設定替換 PASS、#8 不切換；GOV04 啟用後有實際雙文件候選交易，正式產品交易仍未獨立驗證；GOV05 候選跨輪已實證，不含生產或新 Project 對話；GOV06 已結算本窗但完整可靠性 HOLD。維持既有唯一 Writer 及 NEVER_RERUN／HARD_HOLD_NO_PUBLICATION。後續合法可施工輪保留開始觀測、候選父、具名工單、實際產物與收訖；調不到平台 Run ID 仍保留為 null。待有新具名交易或可取得原生配對資料再補實證，不空轉做提交或再跑已驗工作。
