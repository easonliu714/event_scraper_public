/* PUB-OD-02: static Pages read-only freshness, never a dispatch authority.
 * Only docs/data.json and docs/platform_status.json are fetched. Missing
 * publisher receipts remain UNKNOWN; browser clock is not a trusted TTL gate.
 */
(function (root) {
  "use strict";
  const STATES = new Set(["RUNNING", "NOT_DUE", "HOLD", "FAIL", "SUCCESS"]);
  const UNKNOWN = "未提供";
  function validCalendarDay(value) {
    if (typeof value !== "string" || !/^(?!0000)\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const stamp = Date.parse(value + "T00:00:00Z");
    return Number.isFinite(stamp) && new Date(stamp).toISOString().slice(0,10) === value;
  }
  function exactTime(value) {
    const match = typeof value === "string" &&
      /^(\d{4}-\d{2}-\d{2})[T ](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/i.exec(value);
    return match && validCalendarDay(match[1]) && Number.isFinite(Date.parse(value)) ? value : null;
  }
  function safeCount(value) {
    return Number.isSafeInteger(value) && value >= 0 ? value : null;
  }
  function summarize(feed, status) {
    // Keep this static reader aligned with the formal card loader's accepted shape.
    // A malformed response cannot establish a partial or zero publication count.
    const displayFields = ['date', 'location', 'type', 'platform', 'url',
      'img_url', 'description', 'price', 'scraped_at'];
    if (!Array.isArray(feed) || feed.some(row => !row || typeof row !== 'object'
        || Array.isArray(row) || typeof row.title !== 'string' || !row.title.trim()
        || displayFields.some(key => row[key] !== null && typeof row[key] === 'object'))
        || !status || typeof status !== "object" || Array.isArray(status)) {
      throw new Error("READONLY_SCHEMA_HOLD");
    }
    const published = feed.filter(row => row && typeof row === "object" && row.published === true);
    const times = published.map(row => exactTime(row.scraped_at)).filter(Boolean);
    times.sort((a, b) => Date.parse(b) - Date.parse(a));
    const telemetry = status.publisherStatus && typeof status.publisherStatus === "object" &&
      !Array.isArray(status.publisherStatus) ? status.publisherStatus : {};
    const counts = telemetry.counts && typeof telemetry.counts === "object" &&
      !Array.isArray(telemetry.counts) ? telemetry.counts : {};
    const hold = status.production?.eventFeedReleaseState === "HARD_HOLD_NO_PUBLICATION";
    const state = hold ? "HOLD" : STATES.has(telemetry.state) ? telemetry.state : "UNKNOWN";
    return {
      state, publishedCount: published.length,
      lastObserved: times[0] || null,
      lastVerified: exactTime(telemetry.last_verified_at),
      lastSuccess: exactTime(telemetry.last_success),
      lastAttempt: exactTime(telemetry.last_attempt),
      counts: {
        added: safeCount(counts.added), changed: safeCount(counts.changed),
        retained: safeCount(counts.retained), rejected: safeCount(counts.rejected)
      },
      statusReportDate: validCalendarDay(status.reportDate) ? status.reportDate : null,
      ttlAuthority: "NOT_AVAILABLE_NO_TRUSTED_GATEWAY"
    };
  }
  function taipei(value) {
    return value ? new Date(value).toLocaleString("zh-TW", {
      timeZone: "Asia/Taipei", hour12: false
    }) + "（台灣時間）" : UNKNOWN;
  }
  function renderSummary(summary, target) {
    if (!target) return;
    const stateNames = {
      HOLD: "HOLD（禁止新發布，既有正式資料仍可讀）",
      RUNNING: "運作中", NOT_DUE: "未到期", FAIL: "FAIL",
      SUCCESS: "最近一次執行成功", UNKNOWN: "UNKNOWN（缺正式發布收據）"
    };
    const number = value => value === null ? UNKNOWN : String(value);
    const c = summary.counts;
    target.textContent =
      "正式已發布 " + summary.publishedCount + " 筆｜狀態：" + stateNames[summary.state] +
      "\n最近來源觀測：" + taipei(summary.lastObserved) +
      "｜最後實際驗證：" + taipei(summary.lastVerified) +
      "\nPublisher last_success：" + taipei(summary.lastSuccess) +
      "｜last_attempt：" + taipei(summary.lastAttempt) +
      "\n正式變更：新增 " + number(c.added) + "／變更 " + number(c.changed) +
      "／保留 " + number(c.retained) + "／拒絕 " + number(c.rejected) +
      "｜全域 TTL：尚無可信 Gateway 判定" +
      "\n平台工程報告日期：" + (summary.statusReportDate || UNKNOWN) +
      "（非即時發布時間）；Pages 部署與快取可能延遲。";
  }
  async function readJson(name) {
    if (name !== "data.json" && name !== "platform_status.json") {
      throw new Error("READONLY_PATH_HOLD");
    }
    // Bound the entire static JSON read, including body consumption. This is
    // a provisional UI responsiveness budget, not a source quota or CI timeout.
    // Cancel the browser request before releasing the pair; never auto-retry.
    const controller = new AbortController();
    let timer;
    try {
      const deadline = new Promise((_, reject) => {
        timer = setTimeout(() => {
          controller.abort();
          reject(new Error("READONLY_DEADLINE_HOLD"));
        }, 15000);
      });
      const read = async () => {
        const response = await fetch("./" + name + "?read_only=" + Date.now(), {
          cache: "no-store", headers: { "Cache-Control": "no-cache" },
          signal: controller.signal
        });
        if (controller.signal.aborted) throw new Error("READONLY_DEADLINE_HOLD");
        if (response.status === 403 || response.status === 429) {
          throw new Error("READONLY_HTTP_" + response.status + "_HOLD");
        }
        if (!response.ok) throw new Error("READONLY_HTTP_FAILURE");
        return await response.json();
      };
      return await Promise.race([read(), deadline]);
    } finally {
      clearTimeout(timer);
    }
  }
  let pending = null;
  let summaryObservationRows = null;
  function summaryRegressed(rows) {
    return root && typeof root.formalReadOnlyFreshnessRegressed === 'function' &&
      root.formalReadOnlyFreshnessRegressed(rows);
  }
  function renderUnavailable(target) {
    summaryObservationRows = null;
    if (target) target.textContent = "只讀新鮮度資訊暫不可驗證（FAIL/UNKNOWN）；" +
      "不影響既有正式活動卡片，亦不會啟動擷取或發布。請稍後下拉重新讀取。";
  }
  function reconcileVisibleCards() {
    if (summaryObservationRows && summaryRegressed(summaryObservationRows))
      renderUnavailable(document.getElementById("pwa-freshness-detail"));
  }
  function refresh() {
    if (typeof document !== "undefined" &&
        document.querySelector?.('meta[name="eventradar-offline-state"]')?.content === "cached")
      return Promise.resolve(null);
    if (pending) return pending;
    const target = document.getElementById("pwa-freshness-detail");
    if (!target) return Promise.resolve(null);
    // Keep the single-flight guard until BOTH reads settle. Promise.all
    // releases it on the first rejection while its sibling is still in flight.
    // A foreground/pull refresh must not launch a second overlapping pair.
    pending = Promise.allSettled([readJson("data.json"), readJson("platform_status.json")])
      .then(([feedResult, statusResult]) => {
        if (feedResult.status !== "fulfilled" || statusResult.status !== "fulfilled") {
          throw new Error("READONLY_PAIR_HOLD");
        }
        const summary = summarize(feedResult.value, statusResult.value);
        if (summaryRegressed(feedResult.value)) throw new Error("READONLY_OBSERVATION_REGRESSION_HOLD");
        summaryObservationRows = feedResult.value.map(row => ({platform:row.platform,
          source_event_id:row.source_event_id,scraped_at:row.scraped_at}));
        renderSummary(summary, target);
        return summary;
      })
      .catch(() => {
        renderUnavailable(target);
        return null;
      })
      .finally(() => { pending = null; });
    return pending;
  }
  // A restored/backgrounded PWA can keep stale event cards even when the
  // freshness panel re-reads JSON. Reuse the existing formal-feed init() only
  // on BFCache restore or foreground return; never GET source or dispatch.
  let cardsPending = null;
  function refreshPublishedCards() {
    if (typeof document !== "undefined" &&
        document.querySelector?.('meta[name="eventradar-offline-state"]')?.content === "cached")
      return Promise.resolve(null);
    if (!root || typeof root.init !== "function") return Promise.resolve(null);
    if (cardsPending) return cardsPending;
    cardsPending = Promise.resolve().then(() => root.init())
      .catch(() => null)
      .finally(() => { cardsPending = null; });
    return cardsPending;
  }
  const api = { summarize, renderSummary, refresh, refreshPublishedCards, reconcileVisibleCards };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root && typeof document !== "undefined") {
    root.EventRadarReadOnlyFreshness = api;
    root.addEventListener("pageshow", event => {
      // Initial load already runs init() in the existing inline application.
      if (event && event.persisted) void refreshPublishedCards();
      void refresh();
    });
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") {
        void refreshPublishedCards();
        void refresh();
      }
    });
    root.addEventListener("touchend", () => {
      const ptr = document.getElementById("pull-to-refresh");
      if (ptr && ptr.style.top === "60px") void refresh();
    });
  }
})(typeof window === "undefined" ? null : window);


/* V3-G04 local-only candidate. Reuses catalog, preference and IndexedDB
 * logic from the isolated prototype within the Draft's existing JS path. */
(function (root) {
"use strict";
const REGIONS = ['臺北市','新北市','基隆市','桃園市','新竹市','新竹縣','苗栗縣','臺中市','彰化縣','南投縣','雲林縣','嘉義市','嘉義縣','臺南市','高雄市','屏東縣','宜蘭縣','花蓮縣','臺東縣','澎湖縣','金門縣','連江縣'];
const UNKNOWN = '未標示';
const regionOf = (region, location) => {
  const explicit = REGIONS.find(city => region.replaceAll('台','臺') === city);
  if (explicit) return explicit;
  const normalized = location.replaceAll('台','臺');
  const matches = REGIONS.filter(city => normalized.includes(city));
  return matches.length === 1 ? matches[0] : UNKNOWN;
};
const idPart = (s, cap) => typeof s==='string' && s.length<=cap && !/[\x00-\x1f\x7f]/.test(s) ? s.trim() : '';
const clean = (s, cap=200) => typeof s === 'string' ? s.normalize('NFKC').trim().slice(0,cap) : '';
const collate = (a,b) => a < b ? -1 : a > b ? 1 : 0;
const isOwn = (obj,key) => Object.prototype.hasOwnProperty.call(obj,key);
function safeLink(value) {
  if (typeof value !== 'string' || value.length > 2000 || /[\x00-\x20]/.test(value)) return '';
  try {
    const u = new URL(value);
    if (u.protocol !== 'https:' || u.username || u.password) return '';
    u.hash = '';
    return u.href;
  } catch { return ''; }
}
function parsePrice(v) {
  const s = clean(v,80).replace(/[\s,]/g,'');
  if (s === '免費' || s === '0' || s === 'NT$0' || s === '0元') return 0;
  const m = /^(?:NT\$|TWD|\$)?([1-9]\d{0,6})(?:元)?(?:[-~至–](?:NT\$|TWD|\$)?([1-9]\d{0,6})(?:元)?)?$/i.exec(s);
  return m && (!m[2] || Number(m[2]) >= Number(m[1])) ? Number(m[1]) : null;
}
function dateKey(label) {
  const m = /^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2})(?::([0-5]\d))?(Z|[+-]\d{2}:\d{2})?)?$/.exec(label);
  if (!m) return null;
  const d = Date.parse(m[1]+'T00:00:00Z');
  if (!Number.isFinite(d) || new Date(d).toISOString().slice(0,10) !== m[1]) return null;
  if (!m[2]) return Date.parse(m[1]+'T00:00:00+08:00');
  if (!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(m[2])) return null;
  const parsed = Date.parse(m[1]+'T'+m[2]+':'+(m[3]??'00')+(m[4]??'+08:00'));
  return Number.isFinite(parsed) ? parsed : null;
}
// Reminder timestamps do not use dateKey(): dates, local times without an
// explicit offset, and descriptive sale/period text do not authorize a timer.
function exactReminderTime(value) {
  const m=typeof value==='string' && /^(\d{4}-\d{2}-\d{2})T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,3})?)?(Z|[+-](?:0\d|1[0-4]):[0-5]\d)$/.exec(value);
  if (!m || m[2]==='-00:00' || /^[+-]14:(?!00)/.test(m[2])) return null;
  const day=Date.parse(m[1]+'T00:00:00Z');
  const ms=Date.parse(value);
  return Number.isFinite(day) && new Date(day).toISOString().slice(0,10)===m[1] &&
    Number.isSafeInteger(ms) && ms>0 ? ms : null;
}
const KIND_LABEL={show:'活動開始',sale:'售票開始'};
const REMINDER_LIMIT=100;
const PAUSED_REMINDER_LIMIT=100;
const CATCHUP_MS=24*60*60*1000;
const FRESH_OBSERVATION_MS=5*60*1000;
const CLOCK_DRIFT_MS=5000;
const reminderKey = (row,point) => JSON.stringify(['reminder',row.id,point.kind,point.at]);
function qualifiedReminderTimes(row, isOfficialUrl,readWall) {
  if (row.published!==true || row.formal_field_pass!==true || typeof isOfficialUrl!=='function' ||
      !safeLink(row.url) || !isOfficialUrl(row.url)) return [];
  const eventId = typeof row.source_event_id==='number' && Number.isSafeInteger(row.source_event_id)
    ? String(row.source_event_id) : idPart(row.source_event_id,100);
  if (!eventId || !idPart(row.platform,100)) return [];
  const snapshotAt=exactReminderTime(row.scraped_at);
  if (snapshotAt===null || (Number.isSafeInteger(readWall) && snapshotAt>readWall+CLOCK_DRIFT_MS)) return [];
  const observedWithin = value => {
    const at=exactReminderTime(value);
    return at!==null && at<=snapshotAt;
  };
  const stamp = row._formal_field_evidence?.date;
  const result=[];
  if (stamp?.role==='EVENT_SHOW_START' && stamp.decision==='ACCEPTED' &&
      stamp.source===row.url && stamp.source_url===row.url && stamp.event_id===eventId &&
      stamp.value===row.date && observedWithin(stamp.observed_at)) {
    const at=exactReminderTime(stamp.value);
    if(at!==null) result.push({kind:'show',at});
  }
  if (row.golden_accepted===true && Array.isArray(row.detail_evidence) && row.detail_evidence.length<=20) {
    const rows=row.detail_evidence.filter(x=>x?.role==='SALE_START' && x.decision==='GOLDEN_ACCEPTED');
    const times = new Set(rows.map(x => x.source===row.url &&
      x.event_id===eventId && observedWithin(x.observed_at)
        ? exactReminderTime(x.value) : null));
    const [at]=times;
    if (times.size===1 && at!==null) result.push({kind:'sale',at});
  }
  return result;
}
function normalizeCatalog(raw) {
  if (!Array.isArray(raw) || !raw.length || raw.length > 10000) throw new Error('清單空白或格式不符，保留上次有效版本');
  const ids = new Set();
  const rows = raw.map((r,i) => {
    if (!r || typeof r !== 'object' || Array.isArray(r)) throw new Error('清單含無效項目 '+i);
    const title=clean(r.title), location=clean(r.location), date=clean(r.date,80), type=clean(r.type,60)||UNKNOWN;
    const platform=clean(r.platform,100), url=safeLink(r.url), description=clean(r.description,500);
    const sourceID=typeof r.source_event_id === 'number' && Number.isSafeInteger(r.source_event_id) ?
      String(r.source_event_id) : idPart(r.source_event_id,100);
    const source=idPart(r.platform,100);
    const price=typeof r.price==='number' && Number.isSafeInteger(r.price) && r.price>=0 ?
      String(r.price) : clean(r.price,80);
    if (!title || (!url && !(source && sourceID))) throw new Error('清單缺少標題或可核對身分 '+i);
    const id=JSON.stringify(source && sourceID ? ['source',source,sourceID] : ['url',platform,url]);
    if (ids.has(id)) throw new Error('版本含重複來源身分，保留上次有效版本');
    ids.add(id);
    return {id,title,location,date,dateKey:dateKey(date),type,platform,url,description,
      price,priceFrom:parsePrice(price),region:regionOf(clean(r.region),location),
      reminders:r.reminders};
  });
  return rows.sort((a,b)=>collate(a.id,b.id));
}
async function catalogVersion(rows, crypto=globalThis.crypto) {
  if (!crypto?.subtle) throw new Error('需安全環境才可驗證活動版本');
  const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(rows)));
  return [...new Uint8Array(hash)].map(x=>x.toString(16).padStart(2,'0')).join('');
}
function newPersona() {
  return {prefs:{regions:[],types:[],notices:false},favorites:{},read:{},notices:{},reminders:{}};
}
const SORT_ORDERS=['preferred','date','title'];
const sortOrder=value=>SORT_ORDERS.includes(value) ? value : 'preferred';
function sanitizePreferences(input, previous) {
  const regions=Array.isArray(input?.regions) ? [...new Set(input.regions.filter(x=>REGIONS.includes(x)))] : [];
  const types=Array.isArray(input?.types) ? [...new Set(input.types.map(v=>clean(v,60)).filter(knownCategory))].slice(0,60) : [];
  // Saving the separate preference form cannot reset the stored list order.
  const sort=previous?.sort;
  return {regions,types,notices:input?.notices===true,...(SORT_ORDERS.includes(sort) ? {sort} : {})};
}
const knownCategory=value=>Boolean(value) && value!==UNKNOWN;
// Use the same predicate for sorting, filtering, notices, and card explanations.
// A legacy saved placeholder is a constraint, never a match for missing metadata.
const preferred=(r,prefs)=> (prefs.regions.length>0 || prefs.types.length>0) &&
  (!prefs.regions.length||(REGIONS.includes(r.region)&&prefs.regions.includes(r.region))) &&
  (!prefs.types.length||(knownCategory(r.type)&&prefs.types.includes(r.type)));
function preferenceReason(row,prefs) {
  if (!preferred(row,prefs)) return '';
  return '符合偏好：'+[prefs.regions.length ? '縣市 '+row.region : '',
    prefs.types.length ? '類別 '+row.type : ''].filter(Boolean).join('、');
}
function calendarDay(value) {
  return typeof value==='string' && /^(?!0000)\d{4}-\d{2}-\d{2}$/.test(value) &&
    dateKey(value)!==null ? value : '';
}
function matchesActivityDay(row,day) {
  // A literal complete date interval can establish its inclusive calendar
  // days, not that performances occur on every included day.
  const single=calendarDay(row.date);
  if (single) return single===day;
  const span=/^(\d{4}-\d{2}-\d{2})\s*(?:~|〜|至|–|—)\s*(\d{4}-\d{2}-\d{2})$/.exec(row.date);
  if (span) {
    const first=calendarDay(span[1]), last=calendarDay(span[2]);
    return Boolean(first && last && first<=last && first<=day && day<=last);
  }
  // When the source supplied timestamps, only use an already qualified
  // show point; a sale point or arbitrary date-like string is not evidence.
  const show=row.reminders?.find(point=>point.kind==='show');
  if (!Number.isSafeInteger(show?.at)) return false;
  const taiwanMidnight=dateKey(day);
  return show.at>=taiwanMidnight && show.at<taiwanMidnight+24*60*60*1000;
}
function previewRows(rows,filters,persona) {
  const q=clean(filters.query,100).toLocaleLowerCase('zh-TW');
  return rows.filter(r=>
    (!filters.region||r.region===filters.region)&&(!filters.type||r.type===filters.type)&&
    (!filters.day || matchesActivityDay(r,filters.day))&&
    (filters.price==='free' ? r.priceFrom===0 : filters.price==='paid' ? r.priceFrom>0 : filters.price==='unknown' ? r.priceFrom===null : true)&&
    (!filters.favorites||isOwn(persona.favorites,r.id))&&(!filters.unread||!isOwn(persona.read,r.id))&&
    (filters.onlyMatching!==true||preferred(r,persona.prefs))&&
    (!q||[r.title,r.location,r.platform,r.description].join(' ').toLocaleLowerCase('zh-TW').includes(q))
  ).sort((a,b)=>{
    const date=(a.dateKey??Number.MAX_SAFE_INTEGER)-(b.dateKey??Number.MAX_SAFE_INTEGER);
    if (filters.sort==='title') return a.title.localeCompare(b.title,'zh-TW')||date||collate(a.id,b.id);
    if (filters.sort==='preferred') return Number(preferred(b,persona.prefs))-Number(preferred(a,persona.prefs))||date||collate(a.id,b.id);
    return date||collate(a.id,b.id);
  });
}
function favoriteLabel(value) {
  if (typeof value==='string') value={title:value};
  const date=clean(value?.date,80);
  // Archive label and collision key share exactly the displayed spelling.
  const title=clean(value?.title).replace(/\s+/gu,' ').replace(/[\p{Cc}\p{Cf}]/gu,'')
    .replace(/ +/g,' ').trim();
  return {title,date:dateKey(date)===null ? '' : date,
    region:REGIONS.includes(value?.region) ? value.region : ''};
}
const favoriteLabelKey=({title,date,region})=>JSON.stringify([title,date,region]);
function missingFavoriteEntries(catalog,persona) {
  const known=new Set((catalog?.rows??[]).map(row=>row.id));
  return (catalog ? Object.keys(persona.favorites) : []).filter(id=>!known.has(id))
    .map(id=>({id,...favoriteLabel(persona.favoriteTitles?.[id])}));
}
function applyCatalog(local, persona, incoming, expectedVersion, observedAt) {
  if ((local?.version??null)!==expectedVersion) return {status:'conflict',catalog:local,persona};
  if (local?.version===incoming.version) return {status:'unchanged',catalog:local,persona};
  if (local && persona.prefs.notices) {
    const ids=new Set(local.rows.map(r=>r.id));
    for (const r of incoming.rows) {
      if (!ids.has(r.id)&&preferred(r,persona.prefs)&&!isOwn(persona.notices,r.id)) {
        persona.notices[r.id]={id:r.id,title:r.title,created:observedAt,read:false};
      }
    }
  }
  // Backfill old boolean-only favorites before their last known row is
  // replaced; the incoming title wins when the exact same ID is observed.
  for (const version of [local,incoming]) {
    for (const row of version?.rows??[]) {
      if (isOwn(persona.favorites,row.id)) (persona.favoriteTitles??={})[row.id]=favoriteLabel(row);
    }
  }
  return {status:'applied',catalog:{...incoming,observedAt},persona};
}
function setMark(persona, bucket, id, enabled) {
  if (!['favorites','read'].includes(bucket)||typeof id!=='string'||id[0]!=='['||id.length>4500) throw new Error('不支援的個人狀態');
  if (enabled) persona[bucket][id]=true; else delete persona[bucket][id];
}
const DBNAME='eventradar-pwa-v3-draft-local-v1';
function openDB(factory=globalThis.indexedDB, allowCreate=true) {
  return new Promise((resolve,reject)=>{
    if (!factory) return reject(new Error('此瀏覽器未提供 IndexedDB'));
    const req=factory.open(DBNAME,1);
    req.onupgradeneeded=()=>{
      if (!allowCreate) req.transaction.abort();
      else req.result.createObjectStore('kv');
    };
    req.onerror=()=>reject(req.error);
    let blocked=false;
    req.onblocked=()=>{blocked=true;reject(new Error('請關閉其他候選預覽分頁後重試'));};
    req.onsuccess=()=>{
      if (blocked) {req.result.close();return;}
      req.result.onversionchange=()=>req.result.close();
      resolve(req.result);
    };
  });
}
function transact(db,write,fn) {
  return new Promise((resolve,reject)=>{
    const t=db.transaction('kv',write?'readwrite':'readonly');
    const s=t.objectStore('kv');
    const a=s.get('catalog'), b=s.get('persona');
    let result,failure;
    b.onsuccess=()=>{
      try { result=fn(a.result??null,b.result??newPersona(),s); }
      catch (err) { failure=err;t.abort(); }
    };
    t.oncomplete=()=>resolve(result);
    t.onabort=()=>reject(failure??t.error??new Error('本機交易未完成'));
    t.onerror=()=>{};
  });
}
const getLocal = db=>transact(db,false,(catalog,persona)=>({catalog,persona}));
const commitVersion = (db,incoming,expectedVersion,observedAt)=>transact(db,true,(catalog,persona,s)=>{
  if (catalog?.version === expectedVersion && catalog.version !== incoming.version &&
      (incoming.feedStamp === null || catalog.feedStamp !== null && incoming.feedStamp <= catalog.feedStamp))
    return {status:'preserved',catalog,persona};
  const result=applyCatalog(catalog,persona,incoming,expectedVersion,observedAt);
  if (result.status==='applied') {s.put(result.catalog,'catalog');s.put(result.persona,'persona');}
  if (result.status==='unchanged' && incoming.feedStamp !== null &&
      (catalog.feedStamp === null || incoming.feedStamp > catalog.feedStamp)) {
    // Identical projected rows still advance the UI floor, without generating
    // duplicate notices or replacing personal data.
    result.catalog={...catalog,feedStamp:incoming.feedStamp};
    s.put(result.catalog,'catalog');
  }
  return result;
});
function reminderPoint(catalog, id, key) {
  const row=catalog?.rows.find(r=>r.id===id);
  const point=row?.reminders?.find(p=>reminderKey(row,p)===key);
  return point && {row,point};
}
function scanReminders(db,now,proof,stillCurrent=()=>true) {
  return transact(db,true,(catalog,persona,s)=>{
    if (!proof || !Number.isSafeInteger(proof.feedStamp) || catalog?.version!==proof.version ||
        catalog.feedStamp!==proof.feedStamp || !stillCurrent()) return {catalog,persona};
    if (!Number.isSafeInteger(now) || now<=0) throw new Error('本機時間不可用');
    let changed=false;
    for (const [key, entry] of Object.entries(persona.reminders ?? {})) {
      const source=reminderPoint(catalog,entry.rowId,key);
      if (!source || source.row.url!==entry.source || now-entry.at>CATCHUP_MS) {
        // Keep a bounded local explanation, never a deliverable reminder.
        const row=catalog.rows.find(r=>r.id===entry.rowId && r.url===entry.source);
        const reason=source && source.row.url===entry.source ? 'elapsed'
          : row?.reminders?.some(p=>p.kind===entry.kind && p.at!==entry.at) ? 'changed' : 'missing';
        persona.pausedReminders=[
          {key,rowId:entry.rowId,kind:entry.kind,at:entry.at,reason,
            title:entry.title ?? row?.title ?? '原活動'},
          ...(persona.pausedReminders??[]).filter(record=>record.key!==key)
        ].slice(0,PAUSED_REMINDER_LIMIT);
        delete persona.reminders[key]; changed=true;
      } else if (now>=entry.at) {
        if (!isOwn(persona.notices,key)) persona.notices[key]={
          id:key,title:source.row.title,kind:entry.kind,at:entry.at,created:now,read:false
        };
        delete persona.reminders[key]; changed=true;
      }
    }
    if (changed) s.put(persona,'persona');
    return {catalog,persona};
  });
}
class FavoriteNotInCurrentCatalog extends Error {}
class ReminderObservationChanged extends Error {}
function savePersonal(db,change,now=Date.now(),withSnapshot=false,expectedObservation=null,stillCurrent=()=>true) {
  return transact(db,true,(catalog,persona,s)=>{
    if (change.type==='prefs') {
      const next=sanitizePreferences(change.values,persona.prefs);
      if (Array.isArray(change.fields)) {
        if (change.fields.some(key=>!['regions','types','notices'].includes(key))) throw new Error('不支援的偏好欄位');
        if (!change.fields.length) return withSnapshot ? {catalog,persona} : persona;
        persona.prefs={...persona.prefs,...Object.fromEntries(change.fields.map(key=>[key,next[key]]))};
      } else persona.prefs=next;
    }
    else if (change.type==='sort') {
      if (!SORT_ORDERS.includes(change.value)) throw new Error('不支援的排序方式');
      persona.prefs={...persona.prefs,sort:change.value};
    }
    else if (change.type==='mark') {
      if (change.fromShelf) {
        // A different tab may have refreshed or added an identical label.
        const entries=missingFavoriteEntries(catalog,persona);
        const target=entries.find(record=>record.id===change.id);
        if (change.enabled||change.bucket!=='favorites'||!target?.title||
            favoriteLabelKey(target)!==change.labelKey||
            entries.filter(record=>favoriteLabelKey(record)===change.labelKey).length!==1)
          throw new Error('收藏狀態已變更，請先重新讀取。');
      }
      // Validate against the same transaction that will save the mark. An older
      // tab must not create an unlabeled favorite for an ID already removed.
      const addingFavorite=change.bucket==='favorites' && change.enabled;
      const row=addingFavorite && catalog?.rows.find(row=>row.id===change.id);
      if (addingFavorite && !row) throw new FavoriteNotInCurrentCatalog();
      setMark(persona,change.bucket,change.id,change.enabled);
      if (change.bucket==='favorites') {
        if (row) (persona.favoriteTitles??={})[change.id]=favoriteLabel(row);
        else if (!change.enabled && persona.favoriteTitles) delete persona.favoriteTitles[change.id];
      }
    }
    else if (change.type==='noticeRead'&&Object.hasOwn(persona.notices,change.id)) persona.notices[change.id].read=true;
    else if (change.type==='pauseDismiss') {
      if (!(persona.pausedReminders??[]).some(record=>record.key===change.key))
        throw new Error('找不到此暫停提醒紀錄');
      persona.pausedReminders=persona.pausedReminders.filter(record=>record.key!==change.key);
    }
    else if (change.type==='reminder') {
      persona.reminders ??= {};
      if (change.enabled) {
        if (expectedObservation && (catalog?.version!==expectedObservation.version ||
            catalog?.feedStamp!==expectedObservation.feedStamp || !stillCurrent())) throw new ReminderObservationChanged();
        const source=reminderPoint(catalog,change.id,change.key);
        if (!source || source.row.url!==change.source || source.point.at<=now || !Number.isSafeInteger(now) || now<=0 ||
            !Object.hasOwn(KIND_LABEL,source.point.kind) || isOwn(persona.notices,change.key) ||
            (!isOwn(persona.reminders,change.key) && Object.keys(persona.reminders).length>=REMINDER_LIMIT))
          throw new Error('提醒已到期、來源時間已變更或本機提醒已滿');
        persona.reminders[change.key]={
          rowId:source.row.id,source:source.row.url,kind:source.point.kind,at:source.point.at,title:source.row.title
        };
        if (persona.pausedReminders?.some(record=>record.key===change.key))
          persona.pausedReminders=persona.pausedReminders.filter(record=>record.key!==change.key);
      } else if (isOwn(persona.reminders,change.key)) delete persona.reminders[change.key];
      else throw new Error('找不到要取消的提醒');
    }
    else throw new Error('無法儲存指定個人狀態');
    s.put(persona,'persona');return withSnapshot ? {catalog,persona} : persona;
  });
}

// Read-only local freshness floor; malformed calendar timestamps carry no ordering evidence.
function formalObservationStamp(value) {
  if (typeof value !== 'string') return null;
  const match=/^(\d{4}-\d{2}-\d{2})[T ](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/i.exec(value);
  if (!match || match[1].startsWith('0000-')) return null;
  const day=Date.parse(match[1]+'T00:00:00Z');
  if (!Number.isFinite(day) || new Date(day).toISOString().slice(0,10)!==match[1]) return null;
  const stamp=Date.parse(value);
  return Number.isFinite(stamp) ? stamp : null;
}
function projectFormalRows(raw, priceSummary, isOfficialUrl,readWall) {
  // Never use the display-only legacy price label as admission evidence.
  let feedStamp = null;
  if (!Array.isArray(raw) || raw.length > 10000) throw new Error('本機活動清單過大或格式不符');
  const accepted = raw.map(row => {
    if (!row || typeof row !== 'object' || row._candidate)
      throw new Error('候選資料不得進入本機正式活動快照');
    const stamp = formalObservationStamp(row.scraped_at);
    if (Number.isFinite(stamp) && (feedStamp === null || stamp > feedStamp)) feedStamp = stamp;
    const label = priceSummary(row);
    const known = /^(免費|NT\$[0-9,]+)(（詳官方）)$/u.exec(label);
    return {
      platform: row.platform, source_event_id: row.source_event_id, url: row.url, title: row.title,
      location: row.location, region: row.region, type: row.type, date: row.date,
      description: row.description, price: known ? known[1] : '', reminders:qualifiedReminderTimes(row,isOfficialUrl,readWall)
    };
  });
  return { rows:normalizeCatalog(accepted), feedStamp };
}

function bindLocalPanel(document, {factory, crypto, view, clock=()=>Date.now(),
    mono=()=>view?.performance?.now(), arm=(fn,ms)=>view?.setTimeout(fn,ms), clear=id=>view?.clearTimeout(id)}) {
  const node = id => document.getElementById('v3-local-'+id);
  let db, work = Promise.resolve(), opened = false, snapshot, dirty = false, bound=false;
  let preferenceEditRevision=0, preferenceFormBaseline;
  const samePreferenceField=(a,b)=>Array.isArray(a) && Array.isArray(b)
    ? JSON.stringify([...new Set(a)].sort())===JSON.stringify([...new Set(b)].sort()) : a===b;
  let observation=0, fencedThrough=0, proof, timer, clockBlocked=false;
  const browseFacets={region:'',type:'',day:''};
  let facetVersion, availableFacets={region:[],type:[]};
  let missingFavoritesLimit=25;
  const pageSize=50;
  let page=0, lastPage=0, pageContext;
  const bootWall=clock(),bootMono=mono();
  const status = message => { node('status').textContent = message; };
  // Serialize callback ordering within this tab, not at the cost of blocking
  // formal refresh. Cross-tab writes still use IndexedDB and catalog CAS.
  const queue = action => {
    work = work.then(action).catch(() => status('未能更新本機資料，保留上次可用版本。'));
    return work;
  };

  const element = (tag,text) => {
    const el=document.createElement(tag);
    el.textContent=text;
    return el;
  };
  const activityDisclosures = new WeakMap();
  function activityDetails(article,row,open) {
    const details=document.createElement('details');
    details.className='v3-activity-detail';
    details.open=open;
    details.append(element('summary','查看活動詳情'));
    const fields=document.createElement('dl');
    const show=row.reminders?.find(p=>p.kind==='show');
    const sale=row.reminders?.find(p=>p.kind==='sale');
    const point=p=>p ? fmt.format(p.at)+' 臺灣時間' : UNKNOWN;
    for (const [label,value] of [
      ['活動日期／期間（快照所載）',row.date], ['可核對的活動開始',point(show)],
      ['場地',row.location], ['縣市',row.region], ['類別',row.type], ['來源',row.platform],
      ['已核對票價',row.price], ['可核對的售票開始',point(sale)], ['活動簡介',row.description]
    ]) {
      const answer=document.createElement('dd');
      answer.append(element('p',value||UNKNOWN));
      fields.append(element('dt',label),answer);
    }
    details.append(fields,element('p','僅顯示此裝置保存的快照。未標示不代表免費、未開賣或活動取消；即時票況與完整場次未收錄。'));
    activityDisclosures.set(article,{id:row.id,details});
    return details;
  }
  function choices(id, values, selected) {
    node(id).replaceChildren(...values.map(value => {
      const option=element('option',value);
      option.value=value;
      option.selected=selected.includes(value);
      return option;
    }));
  }
  const facetLabels={region:'不限縣市',type:'不限類別'};
  function renderFacets(catalog) {
    const version=catalog?.version??null;
    if (version!==facetVersion) {
      facetVersion=version;
      const regions=new Set(), types=new Set();
      for (const row of catalog?.rows??[]) {
        regions.add(row.region);
        if (knownCategory(row.type)) types.add(row.type);
      }
      availableFacets={region:REGIONS.filter(city=>regions.has(city)),
        type:[...types].sort((a,b)=>a.localeCompare(b,'zh-TW')||collate(a,b))};
      for (const key of ['region','type']) {
        const values=availableFacets[key], selected=browseFacets[key];
        const entries=[['',facetLabels[key]],...values.map(value=>[value,value])];
        // An atomic refresh may remove a selected label. Keep the filter active
        // until the user clears it, rather than silently broadening results.
        if (selected && !values.includes(selected)) entries.push([selected,selected+'（本版無資料）']);
        node('filter-'+key).replaceChildren(...entries.map(([value,label])=>{
          const option=element('option',label);
          option.value=value;
          return option;
        }));
      }
    }
    for (const key of ['region','type']) node('filter-'+key).value=browseFacets[key];
    node('clear-facets').hidden=!(browseFacets.region||browseFacets.type);
    node('filter-day').value=browseFacets.day;
    node('clear-day').hidden=!browseFacets.day;
  }
  const selections = id => Array.from(node(id).selectedOptions, x=>x.value);
  const fmt = new Intl.DateTimeFormat('zh-TW',{timeZone:'Asia/Taipei',dateStyle:'medium',timeStyle:'short'});
  const buttons = (text,action) => {
    const b=element('button',text); b.type='button'; b.addEventListener('click',action); return b;
  };
  function badge() {
    const unread=Object.values(snapshot?.persona?.notices??{}).filter(n=>n.kind&&!n.read).length;
    node('reminder-count').textContent=unread ? `有 ${unread} 筆未讀到期提醒` : '';
  }
  const visible = () => !view || document.visibilityState==='visible';
  function localClock() {
    const wall=clock(),m=mono();
    if (!Number.isSafeInteger(wall) || !Number.isFinite(m) || !Number.isFinite(bootMono) ||
        m<bootMono || Math.abs((wall-bootWall)-(m-bootMono))>CLOCK_DRIFT_MS) clockBlocked=true;
    return clockBlocked ? null : {wall:Math.min(wall,bootWall+Math.floor(m-bootMono)),m};
  }
  function clearDue() {
    if (timer!==undefined) clear(timer);
    timer=undefined;
  }
  function invalidateProof() {
    proof=undefined;
    clearDue();
  }
  function fenceObservation() {
    fencedThrough=observation;
    invalidateProof();
  }
  function beginObservation(epoch) {
    if (!Number.isSafeInteger(epoch) || epoch<=observation) return;
    observation=epoch;
    invalidateProof();
    if (opened && snapshot) render();
  }
  function knownOffline() {
    if (view?.navigator?.onLine!==false) return false;
    fenceObservation();
    return true;
  }
  function stillFresh(check) {
    if (knownOffline()) return null;
    if (check && proof===check && (snapshot?.catalog?.version!==check.version ||
        snapshot?.catalog?.feedStamp!==check.feedStamp)) {
      invalidateProof();
      return null;
    }
    const time=localClock();
    return check && proof===check && check.epoch===observation && visible() &&
      time && time.m>=check.started && time.m-check.started<FRESH_OBSERVATION_MS ? time : null;
  }
  async function openExisting() {
    if (db || !factory?.databases) return;
    // Never create a persona database on a visit that has not opted in.
    if ((await factory.databases()).some(x=>x.name===DBNAME)) db=await openDB(factory,false);
  }
  function planDue() {
    clearDue();
    const time=stillFresh(proof);
    if (!view || !time) return;
    const next=Math.min(...Object.values(snapshot?.persona?.reminders??{}).map(e=>e.at));
    const delay=next-time.wall;
    if (delay>0 && delay<FRESH_OBSERVATION_MS-(time.m-proof.started))
      timer=arm(()=>{timer=undefined;void queue(refreshDue);},delay);
  }
  async function refreshDue() {
    if (!visible()) {clearDue();return;}
    await openExisting();
    if (!db || !visible()) return;
    const check=proof,time=stillFresh(check);
    snapshot=time ? await scanReminders(db,time.wall,check,()=>stillFresh(check)) : await getLocal(db);
    badge();
    if (opened) render(true);
    planDue();
  }
  function personally(change) {
    return queue(async () => {
      if (change.type==='reminder' && change.enabled) {
        if (!stillFresh(proof)) {
          if (opened && snapshot) render();
          status('先成功更新公開清單，再設定本機提醒。');
          return;
        }
        const point=reminderPoint(snapshot?.catalog,change.id,change.key)?.point;
        if (point && point.at<=clock()) {
          if (opened && snapshot) render();
          status(pastReminderLabel(point.kind));
          return;
        }
      }
      if (change.type==='prefs' && change.baseline) {
        change.fields=['regions','types','notices'].filter(key=>
          !samePreferenceField(change.values[key],change.baseline[key]));
      }
      let saved;
      const expectedObservation=change.type==='reminder' && change.enabled ? proof : null;
      try { saved=await savePersonal(db,change,clock(),change.type==='pauseDismiss',
        expectedObservation,()=>stillFresh(expectedObservation)); }
      catch (error) {
        if (error instanceof ReminderObservationChanged) {
          invalidateProof();
          snapshot=await getLocal(db);
          if (opened && snapshot) render();
          status('先成功更新公開清單，再設定本機提醒。');
          return;
        }
        if (!(error instanceof FavoriteNotInCurrentCatalog)) throw error;
        snapshot=await getLocal(db);
        if (proof && (proof.version!==snapshot.catalog?.version || proof.feedStamp!==snapshot.catalog?.feedStamp))
          invalidateProof();
        if (opened) {
          render(true);
          node('count').focus?.();
        }
        status('最新本機清單已不含這筆活動，未加入收藏。');
        return;
      }
      if (change.type==='pauseDismiss') {
        // Dismissing a history record is not an occasion to scan or notify.
        snapshot=saved;
        if (proof && (proof.version!==snapshot.catalog?.version || proof.feedStamp!==snapshot.catalog?.feedStamp))
          invalidateProof();
        render();
        status('已移除此暫停提醒紀錄。');
        return;
      }
      if (change.type==='mark' && change.bucket==='favorites') {
        // An explicit local collection edit is not a reason to scan timers.
        snapshot=await getLocal(db);
        render();
        status(change.enabled ? '已收藏於此瀏覽器。' : '已取消這筆本機收藏。');
        if (change.fromShelf && !node('missing-favorites').hidden)
          node('missing-favorites-heading').focus?.();
        else if (change.fromShelf) node('favorite').focus?.();
        return;
      }
      if (change.type==='prefs') {
        // A queued submit shares the baseline of the form it came from.
        // Advance only successfully saved fields; a newer draft remains intact.
        if (change.baseline) for (const key of change.fields) change.baseline[key]=change.values[key];
        if (change.editRevision===preferenceEditRevision) dirty=false;
      }
      await refreshDue();
      render(true);
      status(change.type==='prefs' && dirty ? '已儲存送出的設定；目前新變更尚未儲存。' : '已儲存於此瀏覽器。');
    });
  }
  function saveOrder(value) {
    return queue(async () => {
      if (!snapshot) return;
      try {
        // Only the personal preference transaction: changing the order must
        // not run a reminder scan or read the network.
        snapshot=await savePersonal(db,{type:'sort',value},undefined,true);
        if (proof && (proof.version!==snapshot.catalog?.version || proof.feedStamp!==snapshot.catalog?.feedStamp))
          invalidateProof();
        render();
        status('排序已儲存於此瀏覽器。');
      } catch {
        render();
        status('無法儲存排序，已保留上次設定。');
      }
    });
  }
  const pastReminderLabel=kind=>kind==='sale'
    ? '售票開始時刻已過，不可補設。不代表已售完。'
    : '活動開始時刻已過，不可補設。';
  function renderMissingFavorites(catalog,persona) {
    const missing=missingFavoriteEntries(catalog,persona);
    const byLabel=new Map();
    for (const favorite of missing) {
      const key=favoriteLabelKey(favorite);
      const group=byLabel.get(key);
      if (group) group.count++;
      else byLabel.set(key,{...favorite,count:1});
    }
    const groups=[...byLabel.values()].sort((a,b)=>a.title.localeCompare(b.title,'zh-TW')||
      collate(a.date,b.date)||collate(a.region,b.region));
    const area=node('missing-favorites');
    area.hidden=!missing.length;
    if (area.hidden) { area.open=false; missingFavoritesLimit=25; }
    node('missing-favorites-heading').textContent='目前未收錄的收藏（'+missing.length+' 筆）';
    node('missing-favorites-list').replaceChildren(...groups.slice(0,missingFavoritesLimit)
      .map(({id,title,date,region,count})=>{
        const name=title||'未保存活動名稱';
        const info='先前日期：'+(date||UNKNOWN)+'｜先前縣市：'+(region||UNKNOWN);
        const item=element('li','');
        item.append(element('span',name),element('p',info));
        if (!title || count>1) {
          item.append(element('p',count+' 筆收藏無法個別辨識，暫不提供單筆取消。'));
        } else {
          const remove=buttons('取消這筆收藏',()=>personally({type:'mark',bucket:'favorites',id,enabled:false,
            fromShelf:true,labelKey:favoriteLabelKey({title,date,region})}));
          remove.setAttribute('aria-label','取消收藏：'+name+'｜'+info);
          item.append(remove);
        }
        return item;
      }));
    node('more-missing-favorites').hidden=groups.length<=missingFavoritesLimit;
  }
  function render(preferences=false) {
    const {catalog,persona}=snapshot;
    badge();
    if (preferences && !dirty) {
      choices('regions',REGIONS,persona.prefs.regions);
      const types=[...new Set([...persona.prefs.types,...(catalog?.rows??[]).map(r=>r.type)].filter(knownCategory))].sort();
      choices('types',types,persona.prefs.types);
      node('notices').checked=persona.prefs.notices;
      preferenceFormBaseline={regions:REGIONS.filter(value=>persona.prefs.regions.includes(value)),
        types:types.filter(value=>persona.prefs.types.includes(value)),notices:persona.prefs.notices};
    }
    const sort=sortOrder(persona.prefs.sort);
    node('sort').value=sort;
    const rows=catalog?.rows??[];
    renderFacets(catalog);
    renderMissingFavorites(catalog,persona);
    const onlyMatching=node('match').checked;
    const filters={
      query:node('search').value,price:node('price').value,favorites:node('favorite').checked,
      unread:node('unread').checked,onlyMatching,sort,...browseFacets
    };
    // The saved match criteria also shape the ordered result set. Ignore
    // unrelated preferences (notices, input order) and non-preference views.
    const matchingContext=(onlyMatching || sort==='preferred') ?
      [[...new Set(persona.prefs.regions)].sort(),[...new Set(persona.prefs.types)].sort()] : null;
    const context=JSON.stringify([catalog?.version??null,{...filters,
      query:clean(filters.query,100).toLocaleLowerCase('zh-TW')},matchingContext]);
    if (pageContext!==context) page=0;
    pageContext=context;
    const list=previewRows(rows,filters,persona);
    lastPage=Math.max(0, Math.ceil(list.length/pageSize)-1);
    page=Math.min(page,lastPage); // Local marks may remove rows without changing the filters.
    const first=page*pageSize, end=Math.min(first+pageSize,list.length);
    node('count').textContent=catalog ? (list.length ?
      `符合 ${list.length} 筆｜顯示第 ${first+1}–${end} 筆` : '符合 0 筆') : '尚未建立本機快照。';
    node('pages').hidden=lastPage===0;
    node('previous-page').disabled=page===0;
    node('next-page').disabled=page===lastPage;
    const saved=persona.prefs;
    let guidance='';
    if (saved.types.length && !saved.types.some(knownCategory)) {
      guidance='已存的偏好類別沒有可核對的名稱。請重新選擇「偏好類別」後儲存。';
    } else if (!saved.regions.length && !saved.types.length) {
      guidance='尚未儲存偏好。選擇「偏好縣市」或「偏好類別」，再點「儲存到此手機」。';
    } else if (catalog && onlyMatching && !list.length) {
      guidance=rows.some(row=>preferred(row,saved))
        ? '本機快照內有符合偏好的活動，但目前的其他篩選條件沒有結果。'
        : '本機快照沒有符合已儲存偏好的活動。';
    }
    node('match-help').textContent=guidance;
    node('clear-match').hidden=!onlyMatching;
    const live=stillFresh(proof);
    const displayNow=clock();
    const rowsNode=node('rows');
    const openDetails=new Set(Array.from(rowsNode.children,article=>activityDisclosures.get(article))
      .filter(prior=>prior?.details.open).map(prior=>prior.id));
    rowsNode.replaceChildren(...list.slice(first,end).map(row => {
      const article=document.createElement('article');
      article.append(element('strong',row.title),
        element('p',[row.date,row.location,row.type,row.price || '票價請見正式清單'].filter(Boolean).join('｜')));
      const reason=preferenceReason(row,saved);
      if (reason) article.append(element('p',reason));
      article.append(activityDetails(article,row,openDetails.has(row.id)));
      for (const [bucket, label, undo] of [['favorites','收藏','取消收藏'],['read','活動標為已讀','活動標為未讀']]) {
        const marked=isOwn(persona[bucket],row.id);
        const button=element('button',marked ? undo : label);
        button.type='button';
        button.addEventListener('click',()=>personally({type:'mark',bucket,id:row.id,enabled:!marked}));
        article.append(button);
      }
      const options=document.createElement('div');
      options.className='v3-reminder-options';
      // Keep both intents visible, even when one has no actionable time.
      // Use only the role-qualified point from the existing projection.
      for (const kind of ['sale','show']) {
        const label=KIND_LABEL[kind];
        const option=document.createElement('div');
        option.className='v3-reminder-option';
        option.append(element('strong',`${label}提醒`));
        const point=row.reminders?.find(p=>p.kind===kind);
        if (!point) {
          option.append(element('p',`尚無可核對的${label}時刻，不可設定。`));
        } else {
          const key=reminderKey(row,point);
          const armed=isOwn(persona.reminders??{},key);
          const posted=isOwn(persona.notices,key) ? persona.notices[key] : null;
          option.append(element('p',`${fmt.format(point.at)} 臺灣時間｜來源：${row.platform}`));
          if (armed) {
            option.append(element('p',live ? '待提醒（已設定）' : '待提醒（需成功更新清單才會記錄）'));
            option.append(buttons(`取消${label}提醒`,
              ()=>personally({type:'reminder',id:row.id,source:row.url,key,enabled:false})));
          } else if (posted) {
            option.append(element('p',posted.read ? '已記錄（已讀）' : '已記錄（未讀）'));
          } else if (!live) {
            option.append(element('p','需成功更新清單才能設定。'));
          } else if (point.at<=displayNow) {
            option.append(element('p',pastReminderLabel(kind)));
          } else {
            option.append(buttons(`設定${label}提醒`,
              ()=>personally({type:'reminder',id:row.id,source:row.url,key,enabled:true})));
          }
        }
        options.append(option);
      }
      article.append(options);
      return article;
    }));
    const pending=Object.entries(persona.reminders??{}).sort((a,b)=>a[1].at-b[1].at)
      .map(([key,entry])=>{
        const row=catalog?.rows.find(r=>r.id===entry.rowId);
        const label=KIND_LABEL[entry.kind];
        const note=live ? '待提醒' : '待提醒（需成功更新清單）';
        const p=element('p',`${label}提醒｜${note}｜${row?.title??'原活動'}｜${fmt.format(entry.at)} 臺灣時間`);
        p.append(buttons(`取消${label}提醒`,()=>personally({type:'reminder',id:entry.rowId,key,enabled:false})));
        return p;
      });
    node('reminders').replaceChildren(...(pending.length ? pending : [element('p','沒有待提醒項目。')]));
    const paused=(persona.pausedReminders??[]).map(entry=>{
      const label=KIND_LABEL[entry.kind];
      const reason=entry.reason==='changed' ? '已核對的時間已變更；請到活動重新設定。'
        : entry.reason==='elapsed' ? '已超過補提醒時間；未發送通知。'
        : '最新清單未提供原活動或原時間的可核對資料；不代表取消。';
      const p=element('p',`${label}提醒｜${entry.title}｜原時間：${fmt.format(entry.at)} 臺灣時間｜${reason}`);
      p.append(buttons('移除這筆紀錄',()=>personally({type:'pauseDismiss',key:entry.key})));
      return p;
    });
    node('paused-reminders').replaceChildren(...(paused.length ? paused : [element('p','沒有暫停的提醒。')]));
    renderInbox(persona);
  }
  function renderInbox(persona) {
    const all=Object.values(persona.notices);
    const unread=all.filter(notice=>!notice.read);
    const unreadOnly=node('inbox-filter').value==='unread';
    const selected=unreadOnly ? unread : all;
    node('inbox-count').textContent=`未讀 ${unread.length} 筆｜本機共 ${all.length} 筆｜顯示 ${Math.min(selected.length,50)} 筆（最多 50 筆）`;
    const inbox=selected.sort((a,b)=>b.created-a.created).slice(0,50).map(notice => {
      const state=notice.read ? '已讀' : '未讀';
      const p=element('p',notice.kind
        ? `${KIND_LABEL[notice.kind]}提醒｜${state}｜${notice.title}｜${fmt.format(notice.at)} 臺灣時間`
        : `${state}｜${notice.title}`);
      if (!notice.read) p.append(buttons('通知標為已讀',()=>personally({type:'noticeRead',id:notice.id})));
      return p;
    });
    const empty=unreadOnly && all.length ? '沒有未讀通知。' : '沒有本機通知記錄。';
    node('inbox').replaceChildren(...(inbox.length ? inbox : [element('p',empty)]));
  }
  async function accept(raw,priceSummary,isOfficialUrl,receipt) {
    snapshot=await getLocal(db);
    const epoch=receipt?.epoch;
    if (!raw || !Number.isSafeInteger(epoch) || epoch!==observation || epoch<=fencedThrough ||
        !Number.isFinite(receipt.mono) || !Number.isSafeInteger(receipt.wall)) return;
    const expected=snapshot.catalog?.version??null;
    const candidate=projectFormalRows(raw,priceSummary,isOfficialUrl,receipt.wall);
    const version=await catalogVersion(candidate.rows,crypto);
    if (epoch!==observation || epoch<=fencedThrough || knownOffline()) return;
    const result=await commitVersion(db,{...candidate,version},expected,clock());
    snapshot=await getLocal(db);
    const t=localClock(), catalogue=snapshot.catalog;
    // A newly read but older/refused feed does not authorize a timed event.
    if (epoch===observation && epoch>fencedThrough && t && visible() && !knownOffline() && t.m>=receipt.mono &&
        t.m-receipt.mono<FRESH_OBSERVATION_MS &&
        Math.abs((t.wall-receipt.wall)-(t.m-receipt.mono))<=CLOCK_DRIFT_MS &&
        Number.isSafeInteger(candidate.feedStamp) && candidate.feedStamp<=receipt.wall+CLOCK_DRIFT_MS &&
        catalogue?.version===version && catalogue.feedStamp===candidate.feedStamp &&
        (result.status==='applied' || result.status==='unchanged')) {
      proof={epoch,version,feedStamp:candidate.feedStamp,started:receipt.mono};
    }
    status(result.status==='preserved' || result.status==='conflict'
      ? '保留上次可用的本機快照。提醒須等成功更新。' : '本機活動快照已就緒。');
  }

  function activate(raw,priceSummary,isOfficialUrl,receipt) {
    beginObservation(receipt?.epoch);
    if (opened) {
      node('panel').hidden=true;
      node('open').setAttribute('aria-expanded','false');
      opened=false;
      return Promise.resolve();
    }
    opened=true;
    node('panel').hidden=false;
    node('open').setAttribute('aria-expanded','true');
    return queue(async () => {
      if (!db) {
        try { db=await openDB(factory); }
        catch { status('瀏覽器無法使用本機資料庫；正式清單不受影響。'); return; }
      }
      if (!bound) {
        bound=true;
        for (const id of ['search','price','favorite','unread','match'])
          node(id).addEventListener('input',()=>{ if (snapshot) render(); });
        for (const key of ['region','type']) {
          const select=node('filter-'+key);
          select.addEventListener('change',()=>{
            const value=select.value;
            if (value!==browseFacets[key] && (!value || availableFacets[key].includes(value))) {
              if (browseFacets[key] && !availableFacets[key].includes(browseFacets[key])) facetVersion=undefined;
              browseFacets[key]=value;
            }
            if (snapshot) render();
          });
        }
        const day=node('filter-day');
        day.addEventListener('change',()=>{
          if (!day.value || calendarDay(day.value)) browseFacets.day=day.value;
          if (snapshot) render();
        });
        node('clear-day').addEventListener('click',()=>{
          browseFacets.day='';
          if (snapshot) render();
          day.focus?.();
        });
        node('clear-facets').addEventListener('click',()=>{
          browseFacets.region=browseFacets.type='';
          if (snapshot) {
            // Drop any now-cleared stale option immediately.
            facetVersion=undefined;
            render();
          }
          node('filter-region').focus?.();
        });
        node('more-missing-favorites').addEventListener('click',()=>{
          if (snapshot) {
            const offset=missingFavoritesLimit;
            missingFavoritesLimit+=25;
            renderMissingFavorites(snapshot.catalog,snapshot.persona);
            node('missing-favorites-list').children[offset]?.querySelector?.('button')?.focus();
          }
        });
        for (const [id,step] of [['previous-page',-1],['next-page',1]]) {
          node(id).addEventListener('click',()=>{
            if (!snapshot || page+step<0 || page+step>lastPage) return;
            page+=step;
            render();
            node('count').focus?.();
          });
        }
        node('sort').addEventListener('change',()=>saveOrder(node('sort').value));
        node('inbox-filter').addEventListener('change',()=>{
          if (snapshot) renderInbox(snapshot.persona);
        });
        node('clear-match').addEventListener('click',()=>{
          node('match').checked=false;
          if (snapshot) render();
          node('match').focus?.();
        });
        node('check-reminders').addEventListener('click',()=>{
          // This is the existing static refresh, not another feed or periodic fetch.
          if (typeof view?.init==='function') void view.init();
          else void queue(refreshDue);
        });
        node('preferences').addEventListener('input', () => { dirty=true; ++preferenceEditRevision; });
        node('preferences').addEventListener('submit', event => {
          event.preventDefault();
          void personally({type:'prefs',editRevision:preferenceEditRevision,baseline:preferenceFormBaseline,
            values:{regions:selections('regions'),types:selections('types'),notices:node('notices').checked}});
        });
      }
      snapshot=await getLocal(db);
      node('controls').disabled=false;
      render(true);
      status(snapshot.catalog ? '顯示瀏覽器保存的本機快照。' : '等待下一次成功讀取正式靜態清單。');
      await accept(raw,priceSummary,isOfficialUrl,receipt);
      await refreshDue();
      render(true);
    });
  }
  function observe(raw,priceSummary,isOfficialUrl,receipt) {
    beginObservation(receipt?.epoch);
    return queue(async()=>{
      await openExisting();
      if (!db) return;
      await accept(raw,priceSummary,isOfficialUrl,receipt);
      await refreshDue();
    });
  }
  function suspend() {
    if (!opened) return;
    opened=false;
    node('panel').hidden=true;
    node('open').setAttribute('aria-expanded','false');
  }
  function foreground(event) {
    // The formal page will announce the next fresh read. Re-entry/restore
    // invalidates context immediately, before queued scans and timer callbacks.
    if (!visible() || event?.type==='visibilitychange' || event?.persisted===true)
      fenceObservation();
    if (visible()) return queue(refreshDue);
  }
  // No periodic background task, permission request, push or OS alarms.
  view?.addEventListener('pageshow',foreground);
  view?.addEventListener('offline',()=>{
    fenceObservation();
    if (opened && snapshot) render();
  });
  if (view) document.addEventListener('visibilitychange',foreground);
  return {activate,observe,suspend,foreground,beginObservation,hasSnapshot:()=>Boolean(snapshot?.catalog)};
}
if (typeof module !== 'undefined' && module.exports)
  module.exports.v3Local={openDB,getLocal,commitVersion,savePersonal,projectFormalRows,bindLocalPanel,scanReminders};
if (root && typeof document !== 'undefined' && document.getElementById('v3-local-panel')) {
  let factory, crypto;
  try { factory=root.indexedDB; crypto=root.crypto; } catch { /* unsupported storage mode */ }
  root.EventRadarV3Local=bindLocalPanel(document,{factory,crypto,view:root});
}
})(typeof window === "undefined" ? null : window);

/* V3-G04 shell only: one matching HTML/JS pair is staged in one CacheStorage
 * entry. Update the version and exact HTML/normalized JS SHA-256 pins when
 * changing this shell. No formal or personal data enters the shell cache. */
(function (root, worker) {
  "use strict";
  const version = "ER-V3-G04-50";
  const htmlSha = "f01bf19b59abfadee4e73c3c0fc2da922332555e97ae2fb4009f3b9897c7e8e4";
  const jsSha = "d85d0ee1d9cccafb47d801698645a3d8a620f6f7062ca8b6c5228d7e285d05d8";
  const assetLimit = 512 * 1024;
  const storedLimit = assetLimit * 7;
  const htmlMarker = '<meta name="eventradar-offline-shell" content="' + version + '">';
  const jsMarker = 'const version = "' + version + '";';
  const cachedMarker = '<meta name="eventradar-offline-state" content="cached">';
  const scriptTag = '<script src="pwa-freshness.js" defer></script>';
  const manifestTag = '<link rel="manifest" href="manifest.json">';
  const scriptName = 'pwa-freshness.js?v3_offline_shell=' + version + '.' + jsSha;
  const cachedScriptTag = '<script src="'+scriptName+'" defer></script>';
  const workerName = 'pwa-freshness.js?v3_offline_worker=' + version;
  // The only older registration actually built by the prior Drafts.
  const legacyWorkerNames = ['pwa-freshness.js?v3_offline_worker=1',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-3','pwa-freshness.js?v3_offline_worker=ER-V3-G04-4',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-5','pwa-freshness.js?v3_offline_worker=ER-V3-G04-6',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-7','pwa-freshness.js?v3_offline_worker=ER-V3-G04-8',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-9','pwa-freshness.js?v3_offline_worker=ER-V3-G04-10',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-11','pwa-freshness.js?v3_offline_worker=ER-V3-G04-12',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-13','pwa-freshness.js?v3_offline_worker=ER-V3-G04-14',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-15','pwa-freshness.js?v3_offline_worker=ER-V3-G04-16',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-17',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-18',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-19',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-20','pwa-freshness.js?v3_offline_worker=ER-V3-G04-21',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-22','pwa-freshness.js?v3_offline_worker=ER-V3-G04-23','pwa-freshness.js?v3_offline_worker=ER-V3-G04-24',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-25',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-26',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-27',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-28',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-29',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-30',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-31',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-32','pwa-freshness.js?v3_offline_worker=ER-V3-G04-33',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-34',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-35',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-36',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-37',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-38',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-39',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-40',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-41',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-42',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-43',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-44',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-45',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-46',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-47',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-48',
    'pwa-freshness.js?v3_offline_worker=ER-V3-G04-49'];
  const isShellScope = scope => scope.pathname !== "/" ||
    ["localhost","127.0.0.1","[::1]"].includes(scope.hostname);
  const exactOne = (text,marker) => text.split(marker).length === 2;
  const bindingOf = scope => ({
    storageKey:new URL("__eventradar_v3_offline_pair__/"+version,scope).href,
    cacheName:"eventradar-v3-shell:"+scope.pathname+":"+version
  });
  // The JS pin includes the HTML pin and every other source byte. Normalize
  // only its unique self-reference to sixty-four zeros before hashing.
  const jsPinMarker = 'const jsSha = "'+jsSha+'";';
  const normalizedPin = 'const jsSha = "'+'0'.repeat(64)+'";';
  const requiredIds = ["v3-offline-banner","v3-offline-reload","v3-offline-enable","v3-local-open",
    "v3-local-panel","v3-local-controls","v3-local-sort","v3-local-preferences","v3-local-match-help",
    "v3-local-clear-match","v3-local-rows","v3-local-pages","v3-local-previous-page","v3-local-next-page","v3-local-filter-region","v3-local-filter-type","v3-local-clear-facets",
    "v3-local-facet-help","v3-local-filter-day","v3-local-clear-day","v3-local-filter-day-help","v3-local-missing-favorites","v3-local-missing-favorites-list",
    "v3-local-more-missing-favorites","v3-local-paused-reminders","v3-local-inbox-filter","v3-local-inbox-count","pwa-freshness-detail"];
  async function digest(text) {
    const raw=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(text));
    return Array.from(new Uint8Array(raw), x=>x.toString(16).padStart(2,"0")).join("");
  }
  async function validPair(pair) {
    return pair?.version===version && typeof pair.html==="string" && typeof pair.js==="string" &&
      /^<!doctype html>\s*<html[ >]/i.test(pair.html) && exactOne(pair.html,"</head>") &&
      exactOne(pair.html,"</body>") && requiredIds.every(id=>exactOne(pair.html,'id="'+id+'"')) &&
      exactOne(pair.html,htmlMarker) && exactOne(pair.html,scriptTag) &&
      exactOne(pair.html,manifestTag) && !pair.html.includes(cachedMarker) &&
      exactOne(pair.js,jsMarker) && exactOne(pair.js,jsPinMarker) &&
      await digest(pair.html)===htmlSha &&
      await digest(pair.js.replace(jsPinMarker,normalizedPin))===jsSha;
  }
  const offlineDocument = html => html.replace(htmlMarker,htmlMarker+cachedMarker)
    .replace(scriptTag,cachedScriptTag).replace(manifestTag,"");

  async function boundedText(response,limit) {
    if (!response.body) throw new Error("OFFLINE_SHELL_BODY_MISSING");
    const reader=response.body.getReader();
    const utf8=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true});
    let out="",size=0;
    try {
      while (true) {
        const next=await reader.read();
        if (next.done) break;
        size+=next.value.byteLength;
        if (size>limit) throw new Error("OFFLINE_SHELL_BODY_LIMIT");
        out+=utf8.decode(next.value,{stream:true});
      }
      return out+utf8.decode();
    } catch (error) {
      void reader.cancel().catch(()=>{});
      throw error;
    } finally { reader.releaseLock(); }
  }

  function serveOfflineShell(sw) {
    const scope=new URL(sw.registration.scope);
    const index=new URL("index.html",scope).href;
    const script=new URL("pwa-freshness.js",scope).href;
    const cachedScript=new URL(scriptName,scope).href;
    const {storageKey,cacheName}=bindingOf(scope);
    if (!isShellScope(scope) || sw.location.href!==new URL(workerName,scope).href) return;

    const readAsset = async(url, mime, signal) => {
      const response=await sw.fetch(url,{cache:"no-store",redirect:"error",credentials:"same-origin",signal});
      if (response.status!==200 || response.url!==url ||
          !mime.test(response.headers.get("Content-Type") || ""))
        throw new Error("OFFLINE_SHELL_ASSET_REJECTED");
      return await boundedText(response,assetLimit);
    };
    sw.addEventListener("install",event=> {
      event.waitUntil((async()=>{
        const controller=new AbortController();
        const timer=setTimeout(()=>controller.abort(),6000);
        try {
          const [html,js]=await Promise.all([
            readAsset(index,/^text\/html\s*(;|$)/i,controller.signal),
            readAsset(script,/^(text|application)\/(x-)?(javascript|ecmascript)\s*(;|$)/i,controller.signal)
          ]);
          const pair={version,html,js};
          if (!await validPair(pair)) throw new Error("OFFLINE_SHELL_ASSET_INTEGRITY_HOLD");
          const body=JSON.stringify(pair);
          if (new TextEncoder().encode(body).byteLength>storedLimit)
            throw new Error("OFFLINE_SHELL_BODY_LIMIT");
          // This scope's install jobs are serialized by the browser. Never
          // replace a version slot, even if a later install would validate
          // under a changed pin. A new pair needs a new version/cache.
          const previous=await sw.caches.match(storageKey,{cacheName});
          if (previous) {
            if (await boundedText(previous,storedLimit)!==body)
              throw new Error("OFFLINE_SHELL_IMMUTABLE_VERSION_HOLD");
            return;
          }
          const cache=await sw.caches.open(cacheName);
          await cache.put(storageKey,new Response(body,{headers:{"Content-Type":"application/json"}}));
        } finally {
          clearTimeout(timer);
          controller.abort();
        }
      })());
    });

    async function saved(type) {
      // Only this version in this exact project scope; never search other apps' caches.
      try {
        const record=await sw.caches.match(storageKey,{cacheName});
        if (!record) return Response.error();
        const pair=JSON.parse(await boundedText(record,storedLimit));
        if (!await validPair(pair)) return Response.error();
        const headers={"Content-Type":type==="html"?"text/html; charset=UTF-8":"application/javascript; charset=UTF-8",
          "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"};
        if (type==="html") headers["Content-Security-Policy"]="default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'";
        return new Response(type==="html"?offlineDocument(pair.html):pair.js,{headers});
      } catch { return Response.error(); }
    }
    sw.addEventListener("fetch",event=>{
      const r=event.request;
      if (r.method!=="GET") return;
      if (r.mode==="navigate" && (r.url===scope.href || r.url===index)) {
        event.respondWith(sw.fetch(r,{cache:"no-store"}).then(async response=>{
          // A same-URL maintenance response must not strand an existing
          // pinned offline shell. Never mask a redirect or access denial.
          if (response.status===503 && !response.redirected && response.url===r.url) {
            const fallback=await saved("html");
            if (fallback.type!=="error") return fallback;
          }
          return response;
        },()=>saved("html")));
      } else if (r.destination==="script" && r.url===cachedScript) {
        // The recovered HTML always gets its own matching JS, even if the
        // network reconnects between the navigation and its script request.
        event.respondWith(saved("js"));
      }
    });
  }

  if (worker) serveOfflineShell(worker);
  if (!root || typeof document==="undefined" || !document.currentScript?.src) return;
  const el = id => document.getElementById("v3-offline-"+id);
  if (document.querySelector?.('meta[name="eventradar-offline-state"]')?.content==="cached") {
    el("banner").hidden=false;
    el("reload").addEventListener("click",()=>root.location.reload());
    const panel=document.getElementById("pwa-freshness-detail");
    panel.textContent="離線期間不會重新讀取正式發布狀態。";
    document.getElementById("v3-local-open").click();
    return;
  }

  const scope=new URL(".",document.currentScript.src);
  const page=new URL(root.location.href);
  const sw=root.navigator.serviceWorker;
  if (!root.isSecureContext || !sw || !isShellScope(scope) || page.origin!==scope.origin ||
      (page.pathname!==scope.pathname && page.pathname!==new URL("index.html",scope).pathname)) return;
  el("controls").hidden=false;
  const expected=new URL(workerName,scope).href;
  const ownedWorkerURLs=new Set([expected,...legacyWorkerNames.map(name=>new URL(name,scope).href)]);
  const isConfirmed=registration=>registration.scope===scope.href &&
    registration.active?.scriptURL===expected && registration.active.state==="activated" &&
    !registration.installing && !registration.waiting;
  const ACTIVATION_PENDING="OFFLINE_SHELL_ACTIVATION_PENDING";
  const ready=async registration=>{
    if (registration.scope!==scope.href) throw new Error("OFFLINE_SHELL_SCOPE_MISMATCH");
    // The previous worker might control this exact page. Do not force
    // activation and do not mistake a staged cache for a serving worker.
    for (let retry=0;!isConfirmed(registration)&&retry<40;retry++) {
      if (registration.waiting && registration.active) throw new Error(ACTIVATION_PENDING);
      if (!registration.installing && !registration.waiting && registration.active?.state!=="activating")
        throw new Error("OFFLINE_SHELL_NOT_ACTIVE");
      await new Promise(resolve=>setTimeout(resolve,250));
    }
    if (!isConfirmed(registration)) throw new Error(ACTIVATION_PENDING);
  };
  el("enable").addEventListener("click",async()=>{
    if (!root.EventRadarV3Local?.hasSnapshot()) {
      el("status").textContent="先在線上讀取活動，建立此瀏覽器的本機快照。";
      return;
    }
    const button=el("enable");
    button.disabled=true;
    try {
      el("status").textContent="正在準備離線啟動畫面…";
      const incumbent=await sw.getRegistration(scope.href);
      if (incumbent?.scope===scope.href && [incumbent.active,incumbent.waiting,incumbent.installing]
          .some(w=>w && !ownedWorkerURLs.has(w.scriptURL)))
        throw new Error("OFFLINE_SHELL_FOREIGN_REGISTRATION");
      const registration=await sw.register(expected,{scope:scope.href,updateViaCache:"none"});
      await ready(registration);
      const {storageKey,cacheName}=bindingOf(scope);
      const record=await root.caches?.match(storageKey,{cacheName});
      if (!record || !await validPair(JSON.parse(await boundedText(record,storedLimit))))
        throw new Error("OFFLINE_SHELL_CACHE_MISSING");
      if (!isConfirmed(registration)) throw new Error(ACTIVATION_PENDING);
      el("status").textContent="已準備離線開啟；只讀取本機快照，不代表活動是最新的。";
    } catch (error) {
      el("status").textContent=error?.message===ACTIVATION_PENDING
        ? "新離線畫面尚未啟用。請關閉此站所有分頁後重新開啟，再確認離線準備。"
        : "離線啟動尚未就緒；不會刪除既有活動、收藏或偏好。";
    } finally { button.disabled=false; }
  });
})(typeof window === "undefined" ? null : window,
   typeof ServiceWorkerGlobalScope !== "undefined" && self instanceof ServiceWorkerGlobalScope ? self : null);
