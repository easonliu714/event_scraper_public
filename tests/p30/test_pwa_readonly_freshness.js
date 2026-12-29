// PUB-OD-02: deterministic static PWA read-only contract; no source GET/dispatch.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { summarize, renderSummary, refresh } = require("../../docs/pwa-freshness.js");

const published = [{
  title: "source verified sample", source_event_id: "2040", published: true,
  scraped_at: "2026-11-08T21:15:54+08:00"
}];
const held = {
  reportDate: "2026-10-28",
  production: { eventFeedReleaseState: "HARD_HOLD_NO_PUBLICATION" }
};

// Fake timers exercise the actual deadline callback without 15s wall-clock waits.
function makeClock() {
  let serial = 0;
  const timers = new Map();
  return {
    set(fn, ms) { const id = ++serial; timers.set(id, { fn, ms }); return id; },
    clear(id) { timers.delete(id); },
    count(ms) { return [...timers.values()].filter(timer => timer.ms === ms).length; },
    fire(ms) {
      for (const [id, timer] of [...timers]) {
        if (timer.ms !== ms || !timers.delete(id)) continue;
        timer.fn();
      }
    }
  };
}
const flush = () => new Promise(resolve => setImmediate(resolve));
const response = body => ({ ok: true, status: 200, json: async () => body });
function delayed() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return { promise, resolve };
}

function browserContext(clock, fetch) {
  const events = new Map();
  const nodes = new Map();
  const saved = new Map();
  const bind = (type, fn) => {
    if (!events.has(type)) events.set(type, []);
    events.get(type).push(fn);
  };
  const createNode = () => ({
    innerHTML: "", textContent: "", value: "", style: {}, children: [], listeners: {},
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children=children; },
    addEventListener(type, fn) { this.listeners[type]=fn; }, setAttribute() {}
  });
  const document = {
    visibilityState: "visible",
    addEventListener: (type, fn) => bind("document:" + type, fn),
    getElementById(id) {
      if (!nodes.has(id)) nodes.set(id, createNode());
      return nodes.get(id);
    },
    createElement: createNode,
    createTextNode: textContent => ({ textContent })
  };
  const context = {
    document, AbortController, URL, fetch, scrollY: 0,
    setTimeout: clock.set, clearTimeout: clock.clear,
    addEventListener: bind, Notification: { permission: "denied" },
    localStorage: { getItem: key => saved.get(key), setItem: (key, value) => saved.set(key, value) },
    console: { error() {} }
  };
  context.window = context;
  vm.createContext(context);
  return {
    context, nodes,
    emit: (type, event) => (events.get(type) || []).map(fn => fn(event))
  };
}

async function testFormalRefreshShapeContract(html) {
  const inline = /<script>([^]*?)<\/script>/.exec(html)[1];
  const current = {
    title: "Last known usable card", url: "https://example.invalid/event/usable",
    platform: "Fixture", type: "Test", scraped_at: "2026-12-15T01:00:00Z"
  };
  const future = { ...current, title: "Last known renewed card",
    url: "https://example.invalid/event/renewed", scraped_at: "2026-12-16T01:00:00Z",
    location: null, description: null, date: "" };
  const clock = makeClock();
  const observed = [];
  let feed = [current];
  let calls = 0;
  const ui = browserContext(clock, async url => {
    assert.match(url, /^data\.json\?t=\d+$/);
    calls++;
    return response(JSON.parse(JSON.stringify(feed)));
  });
  ui.context.EventRadarV3Local = { observe: rows => observed.push(rows.map(row => row.title).join("|")) };
  ui.context.document.getElementById("search").value = "last known";
  vm.runInContext(inline, ui.context);
  await ui.context.init();
  assert.equal(calls, 1);
  const list = ui.nodes.get("event-list");
  const originalMarkup = list.innerHTML;
  let retainedMarkup = originalMarkup;
  const cardEpoch = markup => Number(/onclick="openDetailRow\((\d+),0\)"/.exec(markup)?.[1]);
  const visibleMarkup = markup => markup.replace(/onclick="openDetailRow\(\d+,0\)"/, 'onclick="openDetailRow(EPOCH,0)"');
  const originalStamp = ui.nodes.get("update-time").textContent;
  assert.match(originalMarkup, /Last known usable card/);
  assert.deepEqual(observed, [current.title]);

  const malformedRows = [42, 0, null, undefined, " "].map(title => ({ title }));
  for (const key of ["date", "location", "type", "platform", "url", "img_url",
    "description", "price", "scraped_at"]) malformedRows.push({ [key]: { toString: null } });
  malformedRows.push({ location: [] });
  for (const malformed of malformedRows) {
    feed = [future, { ...future, scraped_at: "2026-12-17T01:00:00Z", ...malformed }];
    const before = calls;
    await ui.context.init();
    assert.equal(calls, before + 1, "schema errors are terminal without refetch");
    assert.equal(list.innerHTML, retainedMarkup, "whole malformed feed keeps the exact currently rendered list, including its click binding");
    assert.equal(ui.nodes.get("update-time").textContent, originalStamp + "（暫未能重新讀取）");
    assert.equal(ui.context.localStorage.getItem("lastDataTime"), current.scraped_at);
    assert.deepEqual(observed, [current.title], "never publish a partial snapshot to the observer");
    assert.equal(vm.runInContext("allEvents.length", ui.context), 1);
    assert.doesNotThrow(() => ui.context.applyFilters(), "search still works on the preserved data");
    // Explicit rerender must keep all card bytes except the retired click generation.
    assert.equal(visibleMarkup(list.innerHTML), visibleMarkup(originalMarkup));
    assert.ok(Number.isSafeInteger(cardEpoch(retainedMarkup)));
    assert.equal(cardEpoch(list.innerHTML), cardEpoch(retainedMarkup) + 1, "explicit rerender retires the old click generation");
    retainedMarkup = list.innerHTML;
  }

  feed = [future];
  await ui.context.init();
  assert.match(list.innerHTML, /Last known renewed card/, "legacy optional unknowns remain compatible");
  assert.deepEqual(observed, [current.title, future.title]);
  feed = [];
  await ui.context.init();
  assert.match(list.innerHTML, /沒有符合條件的活動/);
  assert.equal(ui.nodes.get("update-time").textContent, "無活動更新時間");
  assert.deepEqual(observed, [current.title, future.title, ""], "a genuine empty feed is accepted");
  console.log("PASS PUB_OD_02_INVALID_ROW_REFRESH_PRESERVES_LKG");
}

// R06: real inline app, synthetic same-origin feed only; no source fetch.
async function testFormalObservationRegression(html) {
  const inline = /<script>([^]*?)<\/script>/.exec(html)[1];
  const clock=makeClock();
  const observed=[];
  const row=(title,stamp,id='1')=>({title,platform:'Fixture',type:'Test',
    source_event_id:id,url:'https://example.invalid/event/'+id,scraped_at:stamp});
  const current=row('Current activity','2026-12-16T01:00:00Z');
  const older=row('Older activity','2026-12-15T01:00:00Z');
  const newer=row('Newer activity','2026-12-17T01:00:00Z');
  let feed=[current], calls=0;
  const ui=browserContext(clock,async url=>{
    assert.match(url,/^data\.json\?t=\d+$/);
    calls++;
    return response(JSON.parse(JSON.stringify(feed)));
  });
  ui.context.EventRadarV3Local={observe:rows=>observed.push(rows.map(r=>r.title).join('|'))};
  vm.runInContext(inline,ui.context);
  await ui.context.init();
  const list=ui.nodes.get('event-list'), update=ui.nodes.get('update-time');
  const state=()=>JSON.parse(vm.runInContext('JSON.stringify(allEvents)',ui.context));
  const checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const beforeMarkup=list.innerHTML,beforeStamp=update.textContent;
  feed=[older]; const beforeCalls=calls;
  await ui.context.init();
  check('R06 older observation preserves actual allEvents',()=>assert.deepEqual(state(),[current]));
  check('R06 older observation preserves actual rendered cards',()=>assert.equal(list.innerHTML,beforeMarkup));
  check('R06 older observation preserves dedup marker',()=>assert.equal(ui.context.localStorage.getItem('lastDataTime'),current.scraped_at));
  check('R06 older observation does not notify observer',()=>assert.deepEqual(observed,[current.title]));
  check('R06 no extra fetch for regression',()=>assert.equal(calls,beforeCalls+1));
  check('R06 visible retained-list warning',()=>assert.equal(update.textContent,beforeStamp+'（暫未能重新讀取）'));
  // Same unique identities, but one invalid future-looking calendar value.
  const current2=row('Second current activity','2026-12-16T02:00:00Z','2');
  feed=[current,current2]; await ui.context.init();
  const twoBefore=state();
  feed=[older,row('Impossible future','2027-02-30T10:00:00Z','2')];
  await ui.context.init();
  check('R06 malformed calendar cannot mask a known same-set regression',()=>assert.deepEqual(state(),twoBefore));
  feed=[newer]; await ui.context.init();
  check('R06 legitimate later observation accepted',()=>assert.deepEqual(state(),[newer]));
  check('R06 later observation advances dedup marker',()=>assert.equal(ui.context.localStorage.getItem('lastDataTime'),newer.scraped_at));
  feed=[row('Equal observation correction','2026-12-17T09:00:00+08:00')]; await ui.context.init();
  check('R06 equal instant remains legacy-compatible',()=>assert.equal(state()[0].title,'Equal observation correction'));
  feed=[row('Legacy unknown observation','')]; await ui.context.init();
  check('R06 unknown ordering does not invent version rejection',()=>assert.equal(state()[0].title,'Legacy unknown observation'));
  feed=[]; await ui.context.init();
  check('R06 existing empty feed contract unchanged',()=>assert.deepEqual(state(),[]));
  check('R06 empty feed does not alter prior marker',()=>assert.equal(ui.context.localStorage.getItem('lastDataTime'),'2026-12-17T09:00:00+08:00'));
  // Removing the most recently observed row can be a valid feed change.
  const remaining=row('Remaining activity','2026-12-17T01:00:00Z','3');
  const removed=row('Removed activity','2026-12-18T01:00:00Z','4');
  feed=[remaining,removed]; await ui.context.init();
  feed=[remaining]; await ui.context.init();
  check('R06 legitimate membership removal is not a timestamp rollback',()=>assert.deepEqual(state(),[remaining]));
  const withoutID={...remaining,source_event_id:undefined,title:'Legacy ID absent'};
  feed=[withoutID]; await ui.context.init();
  check('R06 absent source ID is not guessed',()=>assert.equal(state()[0].title,'Legacy ID absent'));
  const mixed1=row('First old','2026-12-15T01:00:00Z','5');
  const mixed2=row('Second old','2026-12-15T02:00:00Z','6');
  feed=[mixed1,mixed2]; await ui.context.init();
  const mixedNew=[{...mixed1,scraped_at:'2026-12-14T01:00:00Z'},
    {...mixed2,scraped_at:'2026-12-16T02:00:00Z'}];
  feed=mixedNew; await ui.context.init();
  check('R06 mixed observations do not imply whole-feed rollback',()=>assert.deepEqual(state(),[mixedNew[1],mixedNew[0]]));
  for(const result of checks) console.log(JSON.stringify(result));
  const failed=checks.filter(x=>!x.pass);
  console.log(`R06_FORMAL_OBSERVATION_REGRESSION ${checks.length-failed.length}/${checks.length}`);
  if(failed.length) throw new Error(`R06_FORMAL_OBSERVATION_REGRESSION: ${failed.length} failures`);
}

async function testFormalReadProjection(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1], checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const row=i=>({title:'Fixture card '+String(i).padStart(3,'0'),platform:'Fixture',type:'Test',
    url:'https://example.invalid/event/'+i,source_event_id:String(i),scraped_at:'2026-12-16T01:00:00Z'});
  const feed=Array.from({length:51},(_,i)=>row(i+1));
  async function create() {
    const ui=browserContext(makeClock(),async url=>{assert.match(url,/^data\.json\?t=\d+$/);return response(JSON.parse(JSON.stringify(feed)));});
    let open=false;
    ui.context.document.getElementById('detail-modal').classList={add(v){if(v==='open')open=true;}};
    ui.context.confirm=()=>true;
    vm.runInContext(inline,ui.context);await ui.context.init();
    return {ui,opened:()=>open,run:code=>vm.runInContext(code,ui.context)};
  }
  const {ui,opened,run}=await create();
  const result=()=>ui.nodes.get('result-count').textContent;
  const chips=()=>ui.nodes.get('status-chips').innerHTML;
  const list=()=>ui.nodes.get('event-list').innerHTML;
  run("filters.status.add('isNew'); currentPage=2; applyFilters();");
  ui.context.openDetail(feed[50].url);
  check('opened detail remains visible',()=>{assert.equal(opened(),true);assert.equal(ui.nodes.get('m-title').textContent,feed[50].title);});
  check('new-only card removed',()=>assert.equal(run('filteredEvents.length'),50));
  check('new-only page clamps',()=>assert.equal(run('currentPage'),1));
  check('read card no longer present',()=>assert.doesNotMatch(list(),/Fixture card 051/));
  check('new-only projected count',()=>assert.match(result(),/顯示 50 筆活動/));
  check('new chip count',()=>assert.match(chips(),/新進活動 <span>50<\/span>/));
  check('read persisted once',()=>assert.deepEqual(JSON.parse(ui.context.localStorage.getItem('readEvents')),[feed[50].url]));
  ui.context.openDetail(feed[50].url);
  check('repeat detail no duplicate receipt',()=>assert.deepEqual(JSON.parse(ui.context.localStorage.getItem('readEvents')),[feed[50].url]));
  ui.context.confirm=()=>false;ui.context.markAllRead();
  check('cancel mark all is no-op',()=>assert.equal(run('readEvents.length'),1));
  ui.context.confirm=()=>true;ui.context.markAllRead();
  check('mark all new-only projection empty',()=>assert.equal(run('filteredEvents.length'),0));
  check('mark all result count zero',()=>assert.match(result(),/顯示 0 筆活動/));
  check('mark all renders empty view',()=>assert.match(list(),/沒有符合條件的活動/));
  check('mark all retains raw catalog',()=>assert.equal(run('allEvents.length'),51));
  check('mark all receipt count',()=>assert.equal(JSON.parse(ui.context.localStorage.getItem('readEvents')).length,51));
  run("filters.status.clear(); applyFilters();");
  check('clearing filter restores all read cards',()=>assert.equal(run('filteredEvents.length'),51));
  const ordinary=await create();ordinary.ui.context.openDetail(feed[0].url);
  check('ordinary new-priority order rederived',()=>assert.equal(ordinary.run('filteredEvents[50].url'),feed[0].url));
  check('ordinary catalog membership retained',()=>assert.equal(ordinary.run('filteredEvents.length'),51));
  const failed=await create();failed.ui.context.localStorage.setItem=()=>{throw Error('synthetic storage failure');};
  failed.run("filters.status.add('isNew'); applyFilters();");
  failed.ui.context.openDetail(feed[0].url);
  check('storage failure current session still reprojects',()=>assert.equal(failed.run('filteredEvents.length'),50));
  const review=await create();review.run('candidateReviewActive=true;');
  review.ui.context.markAllRead();review.ui.context.openDetail(feed[0].url);
  check('candidate mode cannot mutate formal read state',()=>assert.equal(review.run('readEvents.length'),0));
  for(const item of checks)console.log(JSON.stringify(item));
  const passed=checks.filter(x=>x.pass).length;
  console.log('R07_FORMAL_READ_PROJECTION '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R07_FORMAL_READ_PROJECTION failures');
}

async function testFormalObservationPresentation(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1],checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const row=(id,stamp)=>({title:'Fixture '+id,platform:'Fixture',type:'Test',url:'https://example.invalid/event/'+id,source_event_id:id,scraped_at:stamp});
  const old=row('old','2026-12-15T01:00:00Z'), valid=row('valid','2026-12-16T09:00:00+08:00');
  const invalid=row('invalid','not-a-date'), rollover=row('rollover','2027-02-30T10:00:00Z');
  let feed=[invalid,old,rollover,valid], calls=0, notifications=[];
  const ui=browserContext(makeClock(),async url=>{
    assert.match(url,/^data\.json\?t=\d+$/);calls++;return response(JSON.parse(JSON.stringify(feed)));
  });
  function FakeNotification(...args){ notifications.push(args); }
  FakeNotification.permission='granted'; ui.context.Notification=FakeNotification;
  ui.context.localStorage.setItem('myKeywords',JSON.stringify(['Fixture']));
  vm.runInContext(inline,ui.context);await ui.context.init();
  const order=()=>JSON.parse(vm.runInContext('JSON.stringify(allEvents.map(e=>e.source_event_id))',ui.context));
  const label=()=>ui.nodes.get('update-time').textContent;
  const marker=()=>ui.context.localStorage.getItem('lastDataTime');
  const expectedLabel=value=>'更新於: '+new Date(value).toLocaleString();
  check('invalid leading and rollover rows retain membership but cannot outrank valid',()=>assert.deepEqual(order(),['valid','old','invalid','rollover']));
  check('valid latest raw observation saved',()=>assert.equal(marker(),valid.scraped_at));
  check('valid latest label',()=>assert.equal(label(),expectedLabel(valid.scraped_at)));
  check('valid observation permits existing notification',()=>assert.equal(notifications.length,1));
  feed=[invalid,rollover]; await ui.context.init();
  check('unknown-only feed retains rows stable',()=>assert.deepEqual(order(),['invalid','rollover']));
  check('unknown-only feed does not overwrite prior marker',()=>assert.equal(marker(),valid.scraped_at));
  check('unknown-only feed has no invented timestamp',()=>assert.equal(label(),'無活動更新時間'));
  check('unknown-only feed does not notify',()=>assert.equal(notifications.length,1));
  const before=calls;feed={bad:'shape'};await ui.context.init();
  check('terminal malformed refresh is one fetch',()=>assert.equal(calls,before+1));
  check('unknown-only retained feed shows plain failure',()=>assert.equal(label(),'暫未能重新讀取'));
  check('retained list remains intact',()=>assert.deepEqual(order(),['invalid','rollover']));
  const equal=row('equal','2026-12-16T01:00:00Z'),later=row('later','2026-12-17T01:00:00.123456Z');
  feed=[valid,equal,later];await ui.context.init();
  check('strict valid order and stable equal ties',()=>assert.deepEqual(order(),['later','valid','equal']));
  check('valid fractional raw marker retained',()=>assert.equal(marker(),later.scraped_at));
  check('valid timestamp resumes notification',()=>assert.equal(notifications.length,2));
  feed={bad:'shape'};await ui.context.init();
  check('valid retained timestamp warning uses same observation',()=>assert.equal(label(),expectedLabel(later.scraped_at)+'（暫未能重新讀取）'));
  check('malformed refresh not notified',()=>assert.equal(notifications.length,2));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R06_FORMAL_OBSERVATION_PRESENTATION '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R06_FORMAL_OBSERVATION_PRESENTATION failures');
}

async function testFormalDetailRefreshBinding(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1],checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const row=(id,stamp)=>({title:'Fixture '+id,platform:'Fixture',type:'Test',url:'https://example.invalid/event/'+id,source_event_id:id,scraped_at:stamp,location:'Fixture venue',price:'Fixture price'});
  const original=row('1','2026-12-16T01:00:00Z'), other=row('2','2026-12-16T01:00:00Z');
  let feed=[original,other],calls=0;
  const ui=browserContext(makeClock(),async url=>{assert.match(url,/^data\.json\?t=\d+$/);calls++;return response(JSON.parse(JSON.stringify(feed)));});
  function classes(){const values=new Set();return {add:x=>values.add(x),remove:x=>values.delete(x),contains:x=>values.has(x)};}
  const modal=ui.context.document.getElementById('detail-modal'),settings=ui.context.document.getElementById('settings-modal');
  modal.classList=classes();settings.classList=classes();
  ui.context.document.querySelectorAll=()=>[modal,settings];
  ui.context.document.getElementById('m-img').removeAttribute=()=>{};
  vm.runInContext(inline,ui.context);await ui.context.init();
  const opened=()=>modal.classList.contains('open'), read=()=>JSON.parse(ui.context.localStorage.getItem('readEvents')||'[]');
  ui.context.openDetail(original.url);
  check('formal detail initially opened',()=>assert.equal(opened(),true));
  const same={...original,scraped_at:'2026-12-17T01:00:00Z'};
  feed=[same,other];await ui.context.init();
  check('timestamp-only successful refresh preserves detail',()=>assert.equal(opened(),true));
  check('same displayed fields stay visible',()=>assert.equal(ui.nodes.get('m-title').textContent,original.title));
  const before=calls;feed={bad:'shape'};await ui.context.init();
  check('malformed refresh preserves existing detail',()=>assert.equal(opened(),true));
  check('terminal failed refresh one fetch',()=>assert.equal(calls,before+1));
  const changed={...same,location:'Changed venue',scraped_at:'2026-12-18T01:00:00Z'};
  settings.classList.add('open');feed=[changed,other];await ui.context.init();
  check('changed material field retires stale modal',()=>assert.equal(opened(),false));
  check('formal detail invalidation does not close settings',()=>assert.equal(settings.classList.contains('open'),true));
  check('invalidation does not change read mark',()=>assert.deepEqual(read(),[original.url]));
  ui.context.openDetail(changed.url);
  check('manual reopen sees latest field',()=>assert.equal(ui.nodes.get('m-location').textContent,'Changed venue'));
  feed=[other];await ui.context.init();
  check('removed event retires modal',()=>assert.equal(opened(),false));
  check('removal does not mark another row',()=>assert.deepEqual(read(),[original.url]));
  ui.context.openDetail(other.url);
  feed=[other,{...other,title:'Ambiguous second URL'}];await ui.context.init();
  check('duplicate URL becomes ambiguous and retires detail',()=>assert.equal(opened(),false));
  feed=[original];await ui.context.init();ui.context.openDetail(original.url);
  ui.context.closeModal();
  modal.classList.add('open');
  vm.runInContext("candidateReviewActive=true",ui.context);
  ui.nodes.get('m-title').textContent='Independent review detail';
  feed=[];await ui.context.init();
  check('candidate review detail untouched by formal refresh',()=>assert.equal(opened(),true));
  check('candidate review displayed fields untouched',()=>assert.equal(ui.nodes.get('m-title').textContent,'Independent review detail'));
  vm.runInContext("candidateReviewActive=false",ui.context);
  ui.context.closeModal();feed=[original];await ui.context.init();ui.context.openDetail(original.url);
  feed=[];await ui.context.init();
  check('valid empty formal feed retires detail',()=>assert.equal(opened(),false));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R06_FORMAL_DETAIL_REFRESH_BINDING '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R06_FORMAL_DETAIL_REFRESH_BINDING failures');
}

async function testFormalCardDetailIdentity(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1],checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const url='https://example.invalid/shared',unique='https://example.invalid/unique';
  const row=(title,id,link=url)=>({title,platform:'Fixture',source_event_id:id,url:link,type:'Test',
    location:title+' venue',scraped_at:'2026-12-16T01:00:00Z'});
  const a=row('First','1'),b=row('Second','2'),c=row('Unique','3',unique);
  async function mount(initial) {
    let feed=initial;const ui=clockless();
    function clockless(){return browserContext(makeClock(),async path=>{assert.match(path,/^data\.json\?t=\d+$/);return response(JSON.parse(JSON.stringify(feed)));});}
    let opened=false; const modal=ui.context.document.getElementById('detail-modal');
    modal.classList={add(v){if(v==='open')opened=true;},remove(v){if(v==='open')opened=false;}};
    ui.context.document.querySelectorAll=()=>[modal];
    vm.runInContext(inline,ui.context);await ui.context.init();
    return {ui,opened:()=>opened,title:()=>ui.nodes.get('m-title')?.textContent,location:()=>ui.nodes.get('m-location')?.textContent,
      read:()=>JSON.parse(ui.context.localStorage.getItem('readEvents')||'[]'),
      handlers:()=>[...ui.nodes.get('event-list').innerHTML.matchAll(/class="card [^"]*" onclick="([^"]+)"/g)].map(m=>m[1]),
      invoke:s=>vm.runInContext(s,ui.context),refresh:async value=>{feed=value;await ui.context.init();}};
  }
  const shared=await mount([a,b,c]);
  const h=shared.handlers();assert.equal(h.length,3);
  shared.invoke(h[1]);
  check('second shared URL card displays exact selected event',()=>assert.equal(shared.title(),b.title));
  check('second shared URL card displays exact location',()=>assert.equal(shared.location(),b.location));
  check('shared URL selected detail opens',()=>assert.equal(shared.opened(),true));
  check('shared URL selection does not conflate read markers',()=>assert.deepEqual(shared.read(),[]));
  shared.ui.context.closeModal();
  shared.invoke(shared.handlers()[0]);
  check('first shared URL card still selects first event',()=>assert.equal(shared.title(),a.title));
  check('shared URL cards retained',()=>assert.equal(shared.handlers().length,3));
  const direct=await mount([a,b,c]);
  direct.ui.context.openDetail(url);
  check('legacy ambiguous direct URL fails closed',()=>assert.equal(direct.opened(),false));
  check('legacy ambiguous direct URL cannot mark read',()=>assert.deepEqual(direct.read(),[]));
  direct.ui.context.openDetail(unique);
  check('unique legacy direct URL remains usable',()=>assert.equal(direct.title(),c.title));
  check('unique legacy direct URL read receipt unchanged',()=>assert.deepEqual(direct.read(),[unique]));
  const stale=await mount([a,b,c]);
  const oldHandler=stale.handlers()[1];
  await stale.refresh([c,{...b,title:'Updated second',scraped_at:'2026-12-17T01:00:00Z'},a]);
  stale.invoke(oldHandler);
  check('old card token after successful refresh rejected',()=>assert.equal(stale.opened(),false));
  check('old card token cannot write read',()=>assert.deepEqual(stale.read(),[]));
  const duplicate=await mount([a,{...b,source_event_id:'1'},c]);
  duplicate.invoke(duplicate.handlers()[1]);
  check('shared URL duplicate explicit identity cannot select',()=>assert.equal(duplicate.opened(),false));
  check('shared URL duplicate identity cannot mark read',()=>assert.deepEqual(duplicate.read(),[]));
  const missing=await mount([a,{...b,source_event_id:undefined},c]);
  missing.invoke(missing.handlers()[1]);
  check('shared URL missing explicit identity cannot select',()=>assert.equal(missing.opened(),false));
  const elsewhere=await mount([a,b,c,{...a,url:'https://example.invalid/other'}]);
  elsewhere.invoke(elsewhere.handlers()[1]);
  check('shared group identity duplicated elsewhere fails closed',()=>assert.equal(elsewhere.opened(),false));
  const legacy=await mount([{...c,source_event_id:undefined}]);
  legacy.invoke(legacy.handlers()[0]);
  check('unique legacy card remains usable',()=>assert.equal(legacy.title(),c.title));
  check('unique legacy card read persisted',()=>assert.deepEqual(legacy.read(),[unique]));
  const review=await mount([a,b,c]);vm.runInContext('candidateReviewActive=true',review.ui.context);
  review.invoke(review.handlers()[1]);
  check('review mode ignores formal card handler',()=>assert.equal(review.opened(),false));
  check('review mode does not mark read',()=>assert.deepEqual(review.read(),[]));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R07_FORMAL_CARD_DETAIL_IDENTITY '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R07_FORMAL_CARD_DETAIL_IDENTITY failures');
}

async function testReceiptObservationCalendar(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1],checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const ui=browserContext(makeClock(),async path=>{assert.match(path,/^data\.json\?t=\d+$/);return response([]);});
  vm.runInContext(inline,ui.context);await ui.context.init();
  const url='https://example.invalid/event',img='https://example.invalid/fixture.png';
  const row={url,img_url:img,title:'Fixture',date:'2027-01-02',price:'NT$1,200',formal_field_pass:true,golden_accepted:true};
  const metaAt=observed_at=>({sources:[url],field_evidence:{date:{source:url,value:row.date,role:'EVENT_DATE',decision:'REVIEW',observed_at}},
    image_evidence:{source:url,image_url:img,role:'EVENT_IMAGE',decision:'REVIEW',observed_at},
    detail_evidence:[{label:'活動日期',value:row.date,source:url,role:'EVENT_DATE',decision:'REVIEW',observed_at}]});
  const formalAt=observed_at=>({...row,_formal_field_evidence:{price:{source:url,value:row.price,role:'EVENT_ADMISSION_PRICE',decision:'GOLDEN_ACCEPTED',accepted:true,observed_at}},
    detail_evidence:[{label:'活動日期',value:row.date,source:url,role:'EVENT_DATE',decision:'GOLDEN_ACCEPTED',observed_at}]});
  const cases=[['valid leap day UTC','2028-02-29T12:30:00Z',true],['valid offset','2027-01-03T12:30:00+08:00',true],
    ['valid fractional','2027-01-03T12:30:00.123456Z',true],['valid minute offset','2027-01-03 12:30-05:00',true],
    ['invalid nonleap Feb29','2027-02-29T12:00:00Z',false],['invalid Feb30','2028-02-30T12:00:00Z',false],
    ['invalid Apr31','2027-04-31T12:00:00+08:00',false],['invalid 24h','2027-01-03T24:00:00Z',false],
    ['invalid month name','Jan 3 2027 12:00:00Z',false],['invalid naive','2027-01-03T12:00:00',false],
    ['invalid year zero','0000-01-03T12:00:00Z',false],['invalid offset range','2027-01-03T12:00:00+08:60',false]];
  for(const [label,stamp,valid] of cases) {
    const m=metaAt(stamp),f=formalAt(stamp),prior=JSON.stringify([m,f]);
    check(label+' review field',()=>{const got=ui.context.candidateReviewField(row,m,'date',['EVENT_DATE']);
      assert.equal(got.value,valid?row.date:'未確認');assert.equal(got.hold,valid?null:'FIELD_DATE_PROVENANCE_HOLD');});
    check(label+' review image',()=>assert.equal(ui.context.candidateReviewImage(row,m),valid?img:null));
    check(label+' review detail',()=>assert.equal(ui.context.candidateReviewDetailEvidence(row,m).length,valid?1:0));
    check(label+' formal price',()=>assert.equal(ui.context.formalCardPriceSummary(f),valid?'NT$1,200（詳官方）':'票價詳官方資訊'));
    check(label+' formal detail',()=>assert.equal(ui.context.formalEventDetailEvidence(f).length,valid?1:0));
    check(label+' raw receipts unchanged',()=>assert.equal(JSON.stringify([m,f]),prior));
  }
  const validStamp=cases[0][1],bad=metaAt(validStamp),formal=formalAt(validStamp);
  bad.field_evidence.date.source='https://example.invalid/other'; bad.image_evidence.role='OTHER';bad.detail_evidence[0].decision='GOLDEN_ACCEPTED';
  formal._formal_field_evidence.price.decision='REVIEW';formal.detail_evidence[0].source='https://example.invalid/other';
  check('valid clock does not override review source',()=>assert.equal(ui.context.candidateReviewField(row,bad,'date',['EVENT_DATE']).value,'未確認'));
  check('valid clock does not override image role',()=>assert.equal(ui.context.candidateReviewImage(row,bad),null));
  check('valid clock does not promote review detail',()=>assert.equal(ui.context.candidateReviewDetailEvidence(row,bad).length,0));
  check('valid clock does not promote formal price',()=>assert.equal(ui.context.formalCardPriceSummary(formal),'票價詳官方資訊'));
  check('valid clock does not override formal detail source',()=>assert.equal(ui.context.formalEventDetailEvidence(formal).length,0));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R06_RECEIPT_OBSERVATION_CALENDAR '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R06_RECEIPT_OBSERVATION_CALENDAR failures');
}

async function testFormalDisappearedFacetsCanBeCleared(html) {
  const inline = /<script>([^]*?)<\/script>/.exec(html)[1];
  const row = (title, platform, type) => ({title,platform,type,
    url:"https://example.invalid/"+title, scraped_at:"2026-12-20T01:00:00Z"});
  const old=row("Older", "Fixture A", `展覽 <標示> & "試" '讀'`);
  const oldCategoryHTML="展覽 &lt;標示&gt; &amp; &quot;試&quot; &#39;讀&#39;";
  const available=row("Available", "Fixture B", "講座");
  for (const [key, selector, selected] of [
    ["platforms","ticket-platform-chips",old.platform],["types","type-chips",old.type]
  ]) {
    let feed=[old,available];
    let reads=0;
    const ui=browserContext(makeClock(),async()=>{ reads++; return response(feed); });
    const doc=ui.context.document;
    const create=doc.createElement;
    doc.createElement=()=>Object.assign(create(),{classList:{toggle(){}}});
    vm.runInContext(inline,ui.context);
    await ui.context.init();
    vm.runInContext('filters['+JSON.stringify(key)+'].add('+JSON.stringify(selected)+')',ui.context);
    feed=[available];
    await ui.context.init();
    assert.equal(vm.runInContext('filteredEvents.length',ui.context),0,"selection must not silently broaden");
    const root=doc.getElementById(selector);
    if (key==="platforms") {
      const unavailable=root.children.find(button=>button.children[0]?.textContent===selected+" ");
      assert.ok(unavailable,"missing selected source still has an explicit clear control");
      assert.equal(unavailable.children[1].textContent,"0");
      unavailable.listeners.click();
      assert.equal(root.children.some(button=>button.children[0]?.textContent===selected+" "),false);
    } else {
      assert.ok(!root.innerHTML.includes(selected),"source text cannot become category markup");
      const controls=[...root.innerHTML.matchAll(/<button type="button" class="chip category-chip active" data-formal-category="([0-9]+)" aria-pressed="true">([^<]+) <span>0<\/span><\/button>/g)];
      const stale=controls.find(m=>m[2]===oldCategoryHTML);
      assert.ok(stale,"missing selected category is escaped text with clearable zero count");
      const button={dataset:{formalCategory:stale[1]},classList:{toggle(){}},setAttribute(){}};
      const target={closest:selector=>selector==="button[data-formal-category]"?button:null};
      root.contains=node=>node===button;
      root.listeners.click({target,currentTarget:root});
      assert.ok(!root.innerHTML.includes(oldCategoryHTML),"cleared ghost category disappears");
    }
    assert.match(ui.nodes.get("event-list").innerHTML,/Available/,"clear restores the current feed");
    assert.equal(reads,2,"clearing the selected missing choice does not fetch a new feed");
  }
  console.log("PASS R07_FORMAL_DISAPPEARED_FACETS_CLEAR");
}

async function testFreshnessFormalSchemaParity(html,js) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1],checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const current={title:'Fixture current',platform:'Fixture',type:'Test',url:'https://example.invalid/current',scraped_at:'2026-12-16T01:00:00Z',published:true};
  const status={production:{eventFeedReleaseState:'HARD_HOLD_NO_PUBLICATION'}};
  let feed=[current],formalCalls=0,summaryCalls=0;
  const ui=browserContext(makeClock(),async path=>{
    if(/^data\.json\?t=\d+$/.test(path)){formalCalls++;return response(JSON.parse(JSON.stringify(feed)));}
    if(/^\.\/data\.json\?read_only=\d+$/.test(path)){summaryCalls++;return response(JSON.parse(JSON.stringify(feed)));}
    if(/^\.\/platform_status\.json\?read_only=\d+$/.test(path)){summaryCalls++;return response(status);}
    assert.fail('unexpected fetch '+path);
  });
  vm.runInContext(inline,ui.context);vm.runInContext(js,ui.context);
  await ui.context.init();const api=ui.context.EventRadarReadOnlyFreshness;
  const first=await api.refresh();
  check('valid initial published count',()=>assert.equal(first.publishedCount,1));
  const known=ui.nodes.get('event-list').innerHTML, marker=ui.context.localStorage.getItem('lastDataTime');
  const malformed=[['null row',[null]],['array row',[[]]],['missing title',[{published:true}]],['blank title',[{title:' ',published:true}]],
    ['numeric title',[{title:7,published:true}]],['mixed valid invalid',[current,null]],['not array',{title:'Fixture'}]];
  for(const name of ['date','location','type','platform','url','img_url','description','price','scraped_at'])
    malformed.push(['compound '+name,[{...current,[name]:{}}]]);
  for(const [name,raw] of malformed) {
    feed=raw;const beforeF=formalCalls,beforeS=summaryCalls;
    await ui.context.init();const result=await api.refresh();
    check(name+' formal LKG and marker retained',()=>{assert.equal(ui.nodes.get('event-list').innerHTML,known);assert.equal(ui.context.localStorage.getItem('lastDataTime'),marker);});
    check(name+' summary invalid not partial count',()=>{assert.equal(result,null);assert.match(ui.nodes.get('pwa-freshness-detail').textContent,/FAIL\/UNKNOWN/);assert.doesNotMatch(ui.nodes.get('pwa-freshness-detail').textContent,/正式已發布 \d+ 筆/);});
    check(name+' direct schema hold',()=>assert.throws(()=>api.summarize(raw,status),/READONLY_SCHEMA_HOLD/));
    check(name+' bounded attempts unchanged',()=>assert.deepEqual([formalCalls-beforeF,summaryCalls-beforeS],[1,2]));
  }
  feed=[{title:'Legacy no flag',url:'https://example.invalid/legacy'},
    {title:'Explicit unpublished',published:false,url:'https://example.invalid/unpublished'},
    {...current,title:'Published valid',location:null,price:'',scraped_at:'bad'}];
  await ui.context.init();const valid=await api.refresh();
  check('valid legacy and published rows retained',()=>assert.equal(vm.runInContext('allEvents.length',ui.context),3));
  check('published true only count unchanged',()=>assert.equal(valid.publishedCount,1));
  check('bad timestamp remains unknown not schema rejection',()=>assert.equal(valid.lastObserved,null));
  check('HOLD telemetry retained',()=>assert.equal(valid.state,'HOLD'));
  feed=[];await ui.context.init();const empty=await api.refresh();
  check('genuine empty feed accepted by both',()=>{assert.equal(empty.publishedCount,0);assert.equal(vm.runInContext('allEvents.length',ui.context),0);});
  check('genuine zero rendered numeric',()=>assert.match(ui.nodes.get('pwa-freshness-detail').textContent,/正式已發布 0 筆/));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R06_FRESHNESS_FORMAL_SCHEMA_PARITY '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R06_FRESHNESS_FORMAL_SCHEMA_PARITY failures');
}

async function testFreshnessFormalObservationParity(html,js) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1],checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const row=(id,title,stamp)=>({title,source_event_id:id,platform:'Fixture',type:'Test',
    url:'https://example.invalid/'+id,scraped_at:stamp,published:true});
  const old=row('1','Old fixture','2026-12-15T01:00:00Z'), current=row('1','Current fixture','2026-12-16T01:00:00Z');
  const newer=row('1','Newer fixture','2026-12-17T01:00:00Z'), alternate=row('2','Other fixture','2026-12-14T01:00:00Z');
  const status={production:{eventFeedReleaseState:'HARD_HOLD_NO_PUBLICATION'}};
  async function mount(initial,withFormal=true) {
    let formal=[initial],summary=[initial],cardCalls=0,summaryCalls=0;
    const ui=browserContext(makeClock(),async path=>{
      if(/^data\.json\?t=\d+$/.test(path)){cardCalls++;return response(JSON.parse(JSON.stringify(formal)));}
      if(/^\.\/data\.json\?read_only=\d+$/.test(path)){summaryCalls++;return response(JSON.parse(JSON.stringify(summary)));}
      if(/^\.\/platform_status\.json\?read_only=\d+$/.test(path)){summaryCalls++;return response(status);}
      assert.fail('unexpected fetch '+path);
    });
    if(withFormal) vm.runInContext(inline,ui.context);
    vm.runInContext(js,ui.context);
    if(withFormal)await ui.context.init();
    const api=ui.context.EventRadarReadOnlyFreshness;
    return {ui,api,summary:async rows=>{summary=rows;return api.refresh();},formal:async rows=>{formal=rows;return ui.context.init();},
      target:()=>ui.nodes.get('pwa-freshness-detail').textContent,list:()=>ui.nodes.get('event-list')?.innerHTML,
      counts:()=>[cardCalls,summaryCalls]};
  }
  const first=await mount(current),valid=await first.summary([current]);
  check('same visible observation summary initially valid',()=>assert.equal(valid.lastObserved,current.scraped_at));
  const known=first.list(),before=first.counts();
  const regressed=await first.summary([old]);
  check('older same-set summary rejected',()=>assert.equal(regressed,null));
  check('older same-set shows unavailable not false numeric',()=>{assert.match(first.target(),/FAIL\/UNKNOWN/);assert.doesNotMatch(first.target(),/正式已發布 \d+ 筆/);});
  check('freshness rejection retains visible formal card bytes',()=>assert.equal(first.list(),known));
  check('older summary does not trigger more reads',()=>assert.deepEqual(first.counts(),[before[0],before[1]+2]));
  const different=await first.summary([alternate]);
  check('changed membership old timestamp accepted',()=>assert.equal(different.lastObserved,alternate.scraped_at));
  const unknown=await first.summary([{...old,scraped_at:''}]);
  check('unknown same-id timestamp not deemed regression',()=>{assert.equal(unknown.lastObserved,null);assert.equal(unknown.publishedCount,1);});
  const empty=await first.summary([]);
  check('genuine empty accepted as zero',()=>assert.equal(empty.publishedCount,0));
  const again=await first.summary([newer]);
  check('later summary still accepted',()=>assert.equal(again.lastObserved,newer.scraped_at));
  await first.formal([old]);
  check('rejected formal refresh preserves valid newer summary',()=>assert.match(first.target(),/正式已發布 1 筆/));
  const second=await mount(old);await second.summary([old]);
  const beforeNew=second.counts();
  await second.formal([current]);
  check('independent summary arriving before newer cards retired',()=>assert.match(second.target(),/FAIL\/UNKNOWN/));
  check('retirement needs no additional summary fetch',()=>assert.deepEqual(second.counts(),[beforeNew[0]+1,beforeNew[1]]));
  check('new formal card accepted normally',()=>assert.match(second.list(),/Current fixture/));
  const recovered=await second.summary([current]);
  check('matching current summary recovers',()=>assert.equal(recovered.lastObserved,current.scraped_at));
  const third=await mount(old);await third.summary([alternate]);await third.formal([current]);
  check('independent different member summary is not falsely retired',()=>assert.match(third.target(),/正式已發布 1 筆/));
  const standalone=await mount(current,false);const result=await standalone.summary([old]);
  check('standalone read-only API unchanged without formal authority',()=>assert.equal(result.lastObserved,old.scraped_at));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R06_FRESHNESS_FORMAL_OBSERVATION_PARITY '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R06_FRESHNESS_FORMAL_OBSERVATION_PARITY failures');
}

async function testFormalReadReceiptMerge(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1], checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const urls=Array.from({length:4},(_,i)=>'https://example.invalid/read/'+i);
  const row=i=>({title:'Read merge '+i,platform:'Fixture',type:'Test',url:urls[i],source_event_id:String(i),scraped_at:'2026-12-16T01:00:00Z'});
  const saved=new Map();
  async function mount(indices) {
    const ui=browserContext(makeClock(),async()=>response(indices.map(row)));
    ui.context.localStorage={getItem:key=>saved.get(key),setItem:(key,value)=>saved.set(key,value)};
    ui.context.document.getElementById('detail-modal').classList={add(){},remove(){}};
    ui.context.confirm=()=>true;
    vm.runInContext(inline,ui.context);await ui.context.init();
    const run=code=>vm.runInContext(code,ui.context);
    run("filters.status.add('isNew');applyFilters()");
    return {ui,run,open:i=>ui.context.openDetail(urls[i]),bulk:()=>ui.context.markAllRead()};
  }
  const markers=()=>JSON.parse(saved.get('readEvents')||'[]');
  const A=await mount([0,1]), B=await mount([0,1]), C=await mount([2]);
  A.open(0);
  check('first tab persists exact read',()=>assert.deepEqual(markers(),[urls[0]]));
  B.open(1);
  check('stale tab detail preserves other saved read',()=>assert.deepEqual(markers(),[urls[0],urls[1]]));
  check('stale tab reprojects both read rows',()=>assert.equal(B.run('filteredEvents.length'),0));
  check('stale tab reprojects status count',()=>assert.match(B.ui.nodes.get('status-chips').innerHTML,/新進活動 <span>0<\/span>/));
  C.bulk();
  check('stale tab bulk preserves earlier receipts not in its feed',()=>assert.deepEqual(markers(),[urls[0],urls[1],urls[2]]));
  check('bulk local projection complete',()=>assert.equal(C.run('filteredEvents.length'),0));
  const D=await mount([3]);D.ui.context.localStorage.setItem=()=>{throw Error('synthetic local storage write failure');};
  D.open(3);
  check('failed storage maintains current session receipt',()=>assert.ok(D.run('readEvents.includes('+JSON.stringify(urls[3])+')')));
  check('failed storage leaves saved other receipts',()=>assert.deepEqual(markers(),[urls[0],urls[1],urls[2]]));
  D.ui.context.localStorage.setItem=(key,value)=>saved.set(key,value);D.bulk();
  check('next successful mutation preserves session pending receipt',()=>assert.deepEqual(markers(),urls));
  B.bulk();
  check('old tab bulk cannot erase later saved receipts',()=>assert.deepEqual(markers(),urls));
  const F=await mount([0,1,2,3]);
  saved.set('readEvents',JSON.stringify([...urls,'legacy-extra']));
  F.ui.context.localStorage.getItem=()=>{throw Error('synthetic local storage read failure');};
  F.bulk();
  check('failed read does not replace unknown stored receipts',()=>assert.deepEqual(markers(),[...urls,'legacy-extra']));
  saved.set('readEvents',JSON.stringify(urls));
  const E=await mount([0,1,2,3]);
  check('restarted view sees all four read receipts',()=>assert.equal(E.run('filteredEvents.length'),0));
  for(const item of checks)console.log(JSON.stringify(item));
  const passed=checks.filter(x=>x.pass).length;
  assert.equal(passed,checks.length,'formal read receipt merge '+passed+'/'+checks.length);
}

async function testFormalDetailLinkAvailability(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1], checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const urls=['https://example.invalid/first',undefined,null,'','   ',42,'not a URL','/relative-event','http://example.invalid/legacy','https://example.invalid/last'];
  const feed=urls.map((url,i)=>({title:'Link card '+i,platform:'Fixture',type:'Test',url,source_event_id:String(i),scraped_at:'2026-12-16T01:00:00Z'}));
  const ui=browserContext(makeClock(),async()=>response(JSON.parse(JSON.stringify(feed))));
  const node=id=>ui.context.document.getElementById(id);
  const link=node('m-link');link.style.display='block';link.removeAttribute=key=>delete link[key];
  node('detail-modal').classList={add(){},remove(){}};
  vm.runInContext(inline,ui.context);await ui.context.init();
  ui.context.openDetail(urls[0]);
  check('initial valid source link available',()=>{assert.equal(link.href,urls[0]);assert.equal(link.style.display,'block');});
  for(let i=1;i<=7;i++){
    ui.context.openDetail(urls[i]);
    check('unknown source detail remains visible '+i,()=>assert.equal(node('m-title').textContent,feed[i].title));
    check('unknown source link removed and hidden '+i,()=>{assert.ok(!Object.hasOwn(link,'href'));assert.equal(link.style.display,'none');});
    check('unknown source fallback does not promise link '+i,()=>{assert.match(node('m-desc').textContent,/尚無可用的來源連結/);assert.doesNotMatch(node('m-desc').textContent,/請點擊下方按鈕/);});
  }
  ui.context.openDetail(urls[8]);
  check('legacy HTTP link remains available',()=>{assert.equal(link.href,urls[8]);assert.equal(link.style.display,'block');});
  ui.context.openDetail(urls[9]);
  check('later HTTPS link restored',()=>{assert.equal(link.href,urls[9]);assert.equal(link.style.display,'block');});
  check('valid source fallback remains',()=>assert.match(node('m-desc').textContent,/請點擊下方按鈕/));
  ui.context.openDetail(urls[1]);
  vm.runInContext("candidateReviewActive=true;candidateReviewRows=[{title:'Candidate source',platform:'Fixture',type:'Test',url:'https://example.invalid/review',description:'',reasons:[],detailEvidence:[]}]",ui.context);
  node('m-img').removeAttribute=key=>delete node('m-img')[key];
  ui.context.openCandidateDetail(0);
  check('candidate mode restores own verified link',()=>{assert.equal(link.href,'https://example.invalid/review');assert.equal(link.style.display,'block');});
  for(const item of checks)console.log(JSON.stringify(item));
  const passed=checks.filter(x=>x.pass).length;
  assert.equal(passed,checks.length,'formal detail link availability '+passed+'/'+checks.length);
}

async function testFormalReadKeyAuthority(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1], checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const values=[undefined,null,'','  ',7,'https://example.invalid/a','https://example.invalid/shared','https://example.invalid/shared'];
  let feed=values.map((url,i)=>({title:'Read key '+i,platform:'Fixture',type:'Test',url,source_event_id:String(i),scraped_at:'2026-12-16T01:00:00Z'}));
  const ui=browserContext(makeClock(),async()=>response(JSON.parse(JSON.stringify(feed))));
  ui.context.document.getElementById('detail-modal').classList={add(){},remove(){}};
  ui.context.confirm=()=>true;
  const sourceLink=ui.context.document.getElementById('m-link');
  sourceLink.removeAttribute=key=>delete sourceLink[key];
  ui.context.localStorage.setItem('readEvents',JSON.stringify(['','  ']));
  vm.runInContext(inline,ui.context);await ui.context.init();
  const run=code=>vm.runInContext(code,ui.context);
  const saved=()=>JSON.parse(ui.context.localStorage.getItem('readEvents'));
  const visible=()=>Array.from(run('filteredEvents.map(e=>e.title)'));
  run("filters.status.add('isNew');applyFilters()");
  check('legacy blank receipts do not hide unknown activities',()=>assert.equal(visible().length,8));
  check('initial new count includes all display rows',()=>assert.match(ui.nodes.get('status-chips').innerHTML,/新進活動 <span>8<\/span>/));
  ui.context.openDetail(undefined);
  check('unknown URL detail remains available',()=>assert.equal(ui.nodes.get('m-title').textContent,'Read key 0'));
  check('unknown URL detail does not add receipt',()=>assert.equal(run('readEvents.length'),2));
  ui.context.openDetail(7);
  check('numeric URL detail does not add receipt',()=>assert.equal(run('readEvents.length'),2));
  ui.context.openDetail('https://example.invalid/a');
  check('valid exact URL receipt saved',()=>assert.ok(saved().includes('https://example.invalid/a')));
  ui.context.markAllRead();
  check('bulk does not add invalid markers',()=>assert.deepEqual(saved(),['','  ','https://example.invalid/a','https://example.invalid/shared']));
  check('unknown rows remain in unread projection',()=>assert.deepEqual(visible(),['Read key 0','Read key 1','Read key 2','Read key 3','Read key 4']));
  check('new count retains unknown rows',()=>assert.match(ui.nodes.get('status-chips').innerHTML,/新進活動 <span>5<\/span>/));
  check('bulk keeps all raw rows',()=>assert.equal(run('allEvents.length'),8));
  run('filters.status.clear();applyFilters()');
  check('unknown records retain new badges',()=>assert.equal((ui.nodes.get('event-list').innerHTML.match(/badge new/g)||[]).length,5));
  check('known valid records retain read classes',()=>assert.equal((ui.nodes.get('event-list').innerHTML.match(/class="card read"/g)||[]).length,3));
  feed=feed.map((e,i)=>({...e,title:'Next activity '+i,source_event_id:'new-'+i}));
  await ui.context.init();run("filters.status.add('isNew');applyFilters()");
  check('new unknown identities not suppressed by earlier bulk',()=>assert.deepEqual(visible(),['Next activity 0','Next activity 1','Next activity 2','Next activity 3','Next activity 4']));
  check('existing valid exact URL read behavior preserved',()=>assert.ok(!visible().includes('Next activity 5')));
  for(const item of checks)console.log(JSON.stringify(item));
  const passed=checks.filter(x=>x.pass).length;
  assert.equal(passed,checks.length,'formal read key authority '+passed+'/'+checks.length);
}

async function testBoundedReads(html, js) {
  // Both halves: pending headers and unresolved body; a late old result cannot win.
  for (const [name, phase, opposite] of [
    ["data.json", "headers", 200], ["data.json", "body", 429],
    ["platform_status.json", "headers", 403], ["platform_status.json", "body", 200]
  ]) {
    const clock = makeClock();
    const old = delayed();
    const calls = [];
    let release = false;
    const ui = browserContext(clock, (url, options) => {
      calls.push({ url, options });
      assert.match(url, /^\.\/(data|platform_status)\.json\?read_only=\d+$/);
      const data = url.startsWith("./data.") ? published : held;
      if (release) return Promise.resolve(response(data));
      if (!url.startsWith("./" + name + "?")) return Promise.resolve(opposite === 200 ?
        response(data) : { ok: false, status: opposite });
      if (phase === "headers") return old.promise;
      return Promise.resolve({ ok: true, status: 200, json: () => old.promise });
    });
    vm.runInContext(js, ui.context);
    const api = ui.context.EventRadarReadOnlyFreshness;
    const first = api.refresh();
    await flush();
    assert.equal(api.refresh(), first);
    assert.equal(calls.length, 2);
    assert.equal(clock.count(15000), 1, "settled sibling removes its deadline");
    clock.fire(15000);
    assert.equal(await first, null);
    const timed = calls.find(call => call.url.startsWith("./" + name + "?"));
    assert.equal(timed.options.signal.aborted, true, "native fetch/body is aborted");
    assert.match(ui.nodes.get("pwa-freshness-detail").textContent, /FAIL\/UNKNOWN/);
    release = true;
    assert.equal((await api.refresh()).state, "HOLD");
    assert.equal(calls.length, 4);
    assert.equal(clock.count(15000), 0, "successful reads clear deadline timers");
    let lateBodyReads = 0;
    old.resolve(phase === "headers" ? { ok: true, status: 200, json: async () => {
      lateBodyReads++;
      return [];
    } } : []);
    await flush();
    assert.equal(lateBodyReads, 0, "late headers must not start reading a new body");
    assert.match(ui.nodes.get("pwa-freshness-detail").textContent, /正式已發布 1 筆/);
  }

  const inline = [...html.matchAll(/<script>([^]*?)<\/script>/g)][0][1];
  // Load the real inline app, then real deferred script. Startup, pull,
  // BFCache and foreground must all join one formal read on timeout.
  for (const phase of ["headers", "body"]) {
    const clock = makeClock();
    const old = delayed();
    const formalCalls = [];
    const otherCalls = [];
    let current = "delay";
    const item = { ...published[0], title: "Verified recovery card", platform: "Test fixture", type: "Test",
      url: "https://example.invalid/event/verified" };
    const ui = browserContext(clock, (url, options) => {
      if (!url.startsWith("data.json?")) {
        assert.match(url, /^\.\/(data|platform_status)\.json\?read_only=\d+$/);
        otherCalls.push(url);
        return Promise.resolve(response(url.startsWith("./data.") ? [item] : held));
      }
      formalCalls.push({ url, options });
      assert.match(url, /^data\.json\?t=\d+$/);
      assert.equal(options.cache, "no-store");
      if (current === "delay") return phase === "headers" ? old.promise :
        Promise.resolve({ ok: true, status: 200, json: () => old.promise });
      if (current === "malformed") return Promise.resolve(response([null]));
      if (current === "429" || current === "403") {
        return Promise.resolve({ ok: false, status: Number(current) });
      }
      if (current === "transient") {
        current = "ok";
        return Promise.resolve({ ok: false, status: 503 });
      }
      return Promise.resolve(response([item]));
    });
    vm.runInContext(inline, ui.context);
    const first = ui.context.init();  // joins real inline startup call
    vm.runInContext(js, ui.context);
    ui.emit("pageshow", { persisted: false });
    ui.emit("pageshow", { persisted: true });
    ui.emit("document:visibilitychange");
    ui.nodes.get("pull-to-refresh").style.top = "60px";
    const pull = ui.emit("touchend")[0];
    await flush();
    assert.equal(ui.context.init(), first, "all formal-card call sites share the pending promise");
    assert.equal(formalCalls.length, 1, "startup, restore, foreground and pull do not overlap");
    assert.equal(otherCalls.length, 2, "separate panel starts only one data/status pair");
    assert.equal(clock.count(15000), 1, "formal startup still has its own absolute deadline");
    clock.fire(15000);
    await Promise.all([first, pull]);
    clock.fire(500);
    assert.equal(formalCalls[0].options.signal.aborted, true);
    assert.equal(ui.nodes.get("pull-to-refresh").style.top, "-50px");
    assert.match(ui.nodes.get("event-list").innerHTML, /連線不穩/);
    current = "ok";
    await ui.context.init();
    assert.equal(formalCalls.length, 2);
    assert.match(ui.nodes.get("event-list").innerHTML, /Verified recovery card/);
    let lateBodyReads = 0;
    old.resolve(phase === "headers" ? { ok: true, status: 200, json: async () => {
      lateBodyReads++;
      return [];
    } } : []);
    await flush();
    assert.equal(lateBodyReads, 0, "aborted formal headers must not start reading a new body");
    assert.match(ui.nodes.get("event-list").innerHTML, /Verified recovery card/);
    // Terminal statuses and malformed bodies do not cause additional reads or erase valid cards.
    for (const terminal of ["403", "429", "malformed"]) {
      current = terminal;
      const before = formalCalls.length;
      await ui.context.init();
      assert.equal(formalCalls.length, before + 1);
      assert.match(ui.nodes.get("event-list").innerHTML, /Verified recovery card/);
      assert.match(ui.nodes.get("update-time").textContent, /暫未能重新讀取/);
    }
    // A transient response retains the same guard and absolute deadline over backoff.
    current = "transient";
    const retried = ui.context.init();
    await flush();
    assert.equal(ui.context.init(), retried);
    assert.equal(clock.count(15000), 1);
    assert.equal(clock.count(1000), 1);
    const before = formalCalls.length;
    clock.fire(1000);
    await retried;
    assert.equal(formalCalls.length, before + 1);
    assert.equal(clock.count(15000), 0);
    assert.doesNotMatch(ui.nodes.get("update-time").textContent, /暫未能重新讀取/);
    // If the overall deadline hits during retry backoff, no late request is sent.
    current = "transient";
    const expiring = ui.context.init();
    await flush();
    const beforeExpiry = formalCalls.length;
    clock.fire(15000);
    await expiring;
    clock.fire(1000);
    await flush();
    assert.equal(formalCalls.length, beforeExpiry);
  }
  console.log("PASS PUB_OD_02_HEADER_BODY_DEADLINE_LATE_RESULT_READONLY_RECOVERY");
  console.log("PASS PUB_OD_02_FORMAL_INIT_STARTUP_PULL_BFCACHE_RESUME_AND_RETRY_DEADLINE");
}

async function testLocalPreferenceIsolation(html) {
  const inline = /<script>([^]*?)<\/script>/.exec(html)[1];
  const modes = ["blocked", "corrupt JSON", "non-list", "mixed-list", "quota", "normal"];
  const failed = [];
  for (const mode of modes) {
    const title = "Fixture activity";
    const row = { ...published[0], title };
    const values = mode === "corrupt JSON" ? { myKeywords: "{", readEvents: "[" } :
      mode === "non-list" ? { myKeywords: "null", readEvents: "{}" } :
      mode === "mixed-list" ? { myKeywords: '[3, "fixture"]', readEvents: '[null]' } : {};
    let calls = 0;
    let alerts = 0;
    const clock = makeClock();
    const ui = browserContext(clock, async url => {
      calls++;
      assert.match(url, /^data\.json\?t=\d+$/);
      return { ok: true, status: 200, json: async () => [row] };
    });
    ui.context.Notification = function () { alerts++; };
    ui.context.Notification.permission = "granted";
    const storage = {
      getItem: key => values[key] ?? null,
      setItem(key, value) {
        if (mode === "quota") throw new Error("QuotaExceededError");
        values[key] = value;
      }
    };
    if (mode === "blocked") {
      Object.defineProperty(ui.context, "localStorage", {
        get() { throw new Error("SecurityError"); }
      });
    } else {
      ui.context.localStorage = storage;
      if (mode === "quota" || mode === "normal") values.myKeywords = '["fixture"]';
    }
    try {
      vm.runInContext(inline, ui.context);
      await ui.context.init();
      assert.equal(calls, 1);
      assert.match(ui.nodes.get("event-list").innerHTML, /Fixture activity/);
      assert.match(ui.nodes.get("update-time").textContent, /更新於/);
      await ui.context.init();
      assert.equal(calls, 2);
      assert.match(ui.nodes.get("event-list").innerHTML, /Fixture activity/);
      assert.equal(alerts, mode === "normal" || mode === "mixed-list" ? 1 : 0);
    } catch (error) {
      failed.push(mode + ": " + error.message.split("\n")[0]);
    }
  }
  assert.deepEqual(failed, []);
  console.log("PASS PUB_OD_02_LOCAL_SETTINGS_FAILURES_DO_NOT_BLOCK_FORMAL_CARDS");
}

async function testOptionalNotificationIsolation(html) {
  const inline = /<script>([^]*?)<\/script>/.exec(html)[1];
  const missed = [];
  for (const mode of ["unsupported", "constructor rejected", "normal granted"]) {
    let reads = 0;
    let deliveries = 0;
    const clock = makeClock();
    const ui = browserContext(clock, async url => {
      assert.match(url, /^data\.json\?t=\d+$/);
      reads++;
      return { ok: true, status: 200, json: async () =>
        [{ ...published[0], title: "Optional alert fixture" }] };
    });
    ui.context.localStorage.setItem("myKeywords", '["optional"]');
    if (mode === "unsupported") delete ui.context.Notification;
    else {
      ui.context.Notification = function () {
        deliveries++;
        if (mode === "constructor rejected") throw new TypeError("Unavailable in this context");
      };
      ui.context.Notification.permission = "granted";
    }
    try {
      vm.runInContext(inline, ui.context);
      await ui.context.init();
      assert.equal(reads, 1);
      assert.match(ui.nodes.get("event-list").innerHTML, /Optional alert fixture/);
      await ui.context.init();
      assert.equal(reads, 2);
      assert.match(ui.nodes.get("event-list").innerHTML, /Optional alert fixture/);
      assert.match(ui.nodes.get("update-time").textContent, /更新於/);
      assert.doesNotMatch(ui.nodes.get("update-time").textContent, /暫未能重新讀取/);
      assert.equal(deliveries, mode === "unsupported" ? 0 : 1);
      if (mode === "unsupported") {
        assert.match(ui.nodes.get("notify-status").textContent, /不支援/);
      }
    } catch (error) {
      missed.push(mode + ": " + error.message.split("\n")[0]);
    }
  }
  assert.deepEqual(missed, []);
  console.log("PASS PUB_OD_02_OPTIONAL_NOTIFICATION_DOES_NOT_BLOCK_FORMAL_CARDS");
}

// Async request/commit model for branch CI; this is not native Android IDB.
function testFactory() {
  const objects = new Map();
  let opens = 0;
  let rejectWrite = false;
  const db = {
    close() {},
    transaction(store, mode) {
      assert.equal(store, "kv");
      let aborted = false;
      const pending = new Map();
      const tx = {
        error:null,
        abort() {
          if (aborted) return;
          aborted=true;
          queueMicrotask(()=>tx.onabort());
        },
        objectStore() { return {
          get(key) {
            const req={};
            queueMicrotask(()=>{
              if (!aborted) {
                req.result=structuredClone(objects.get(key));
                req.onsuccess?.();
              }
            });
            return req;
          },
          put(value,key) {
            assert.equal(mode,"readwrite");
            if (rejectWrite) { rejectWrite=false; throw new Error("quota"); }
            pending.set(key,structuredClone(value));
          }
        }; }
      };
      setImmediate(()=>{
        if (aborted) return;
        for (const [key,value] of pending) objects.set(key,value);
        tx.oncomplete();
      });
      return tx;
    }
  };
  return {
    opens:()=>opens, rejectNextWrite:()=>{ rejectWrite=true; },
    // Simulate state written by an older deployed shell without reusing its write path.
    setLegacyPersona:value=>objects.set("persona",structuredClone(value)),
    databases:async()=>opens ? [{name:"eventradar-pwa-v3-draft-local-v1",version:1}] : [],
    open(name,version) {
      opens++;
      assert.equal(name,"eventradar-pwa-v3-draft-local-v1");
      assert.equal(version,1);
      const request={result:db};
      queueMicrotask(()=>request.onsuccess());
      return request;
    }
  };
}

async function testLocalV3() {
  const {openDB,getLocal,commitVersion,savePersonal,projectFormalRows,bindLocalPanel} =
    require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  const factory=testFactory();
  const item = { title:"樣本 <b>只作文字</b>", type:"展覽", location:"臺北市",
    source_event_id:"one", platform:"fixture", url:"https://example.invalid/event?id=1",
    price:"NT$100", scraped_at:"2026-11-08T21:15:54+08:00" };
  const data = projectFormalRows([item], ()=>"票價詳官方資訊");
  assert.equal(data.rows[0].priceFrom,null,"legacy price is not evidence");
  assert.equal(projectFormalRows([item],()=> "免費（詳官方）").rows[0].priceFrom,0);
  assert.equal(projectFormalRows([item],()=> "NT$100 起（詳官方）").rows[0].priceFrom,null);
  assert.throws(()=>projectFormalRows([{...item,_candidate:true}],()=>""), /候選資料/);
  assert.throws(()=>projectFormalRows([item,item],()=>""),/重複/);

  const db=await openDB(factory);
  const old={...data,version:"v1"};
  assert.equal((await commitVersion(db,old,null,10)).status,"applied");
  await savePersonal(db,{type:"prefs",values:{regions:["臺北市"],types:["展覽"],notices:true}});
  await savePersonal(db,{type:"mark",bucket:"favorites",id:data.rows[0].id,enabled:true});
  assert.equal((await commitVersion(db,{...old,feedStamp:data.feedStamp+200},"v1",15)).status,"unchanged");
  assert.equal((await getLocal(db)).catalog.feedStamp,data.feedStamp+200);
  const newer=projectFormalRows([item,{...item,title:"第二筆",source_event_id:"two"}],()=> "");
  const v2={...newer,version:"v2",feedStamp:data.feedStamp+100};
  assert.equal((await commitVersion(db,v2,"v1",20)).status,"preserved","older feed floor must win");
  v2.feedStamp=data.feedStamp+300;
  assert.equal((await commitVersion(db,v2,"wrong-context",30)).status,"conflict");
  factory.rejectNextWrite();
  await assert.rejects(commitVersion(db,v2,"v1",30),/quota/);
  assert.equal((await getLocal(db)).catalog.version,"v1");
  assert.equal((await commitVersion(db,v2,"v1",30)).status,"applied");
  const reopened=await openDB(factory);
  const local=await getLocal(reopened);
  assert.equal(local.catalog.version,"v2");
  assert.equal(local.persona.favorites[data.rows[0].id],true);
  assert.equal(Object.keys(local.persona.notices).length,1);

  // Exercise entrypoint with an offline reread: no fetch API is supplied.
  const browserFactory=testFactory();
  const ui=browserContext(makeClock(),()=>assert.fail("local panel must not fetch"));
  const panel=bindLocalPanel(ui.context.document,{factory:browserFactory,crypto:webcrypto});
  await panel.observe([item],()=> "");
  assert.equal(browserFactory.opens(),0,"no database until user opts in");
  await panel.activate([item],()=> "",null,{epoch:1,wall:Date.now(),mono:0});
  assert.match(ui.nodes.get("v3-local-count").textContent,/符合 1 筆/);
  await panel.observe([item,item],()=> "",null,{epoch:2,wall:Date.now(),mono:0});
  assert.match(ui.nodes.get("v3-local-status").textContent,/保留/);
  const offline=bindLocalPanel(ui.context.document,{factory:browserFactory,crypto:webcrypto});
  await offline.activate(null,()=> "");
  assert.match(ui.nodes.get("v3-local-status").textContent,/保存的本機快照/);
  assert.match(ui.nodes.get("v3-local-count").textContent,/符合 1 筆/);
  offline.suspend();
  assert.equal(ui.nodes.get("v3-local-panel").hidden,true);
  console.log("PASS V3_G04_LOCAL_OPT_IN_ATOMIC_CATALOG_LKG_AND_PERSONAL_MARKS");
}




async function testMissingFavoriteShelf(html) {
  const {bindLocalPanel,openDB,getLocal,savePersonal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  assert.match(html,/<details id="v3-local-missing-favorites" hidden>/);
  const factory=testFactory(), db=await openDB(factory);
  const at=Date.parse("2026-12-14T12:00:00+08:00");
  const newer="2026-12-14T11:00:00+08:00", older="2026-12-14T10:00:00+08:00";
  const item=(id,title,stamp)=>({source_event_id:id,platform:"fixture",title,
    url:"https://example.invalid/"+id,date:"2027-01-02",location:"臺北市",
    description:"Do not copy this detail",scraped_at:stamp});
  const first=item("one","<img src=invalid> 同名",older);
  const second=item("two",first.title,newer);
  const id=identity=>JSON.stringify(["source","fixture",identity]);
  factory.setLegacyPersona({prefs:{regions:[],types:[],notices:false},
    favorites:{[id("legacy")]:true},read:{},notices:{},reminders:{}});
  const makeUI=()=>browserContext(makeClock(),()=>assert.fail("favorite shelf must not fetch"));
  const makePanel=ui=>bindLocalPanel(ui.context.document,{factory,crypto:webcrypto,
    clock:()=>at,mono:()=>0,arm:()=>assert.fail("favorite shelf must not arm")});
  const price=()=>"", receipt=epoch=>({epoch,wall:at,mono:0});
  const ui=makeUI(), panel=makePanel(ui);
  await panel.activate([first],price,undefined,receipt(1));
  const click=(node,label)=>node.children.find(el=>el.textContent===label).listeners.click();
  const currentRows=ctx=>ctx.nodes.get("v3-local-rows").children;
  const shelf=ctx=>ctx.nodes.get("v3-local-missing-favorites-list").children;
  const names=ctx=>shelf(ctx).map(row=>row.children[0].textContent);
  const find=(ctx,label)=>shelf(ctx).find(row=>row.children[0].textContent===label);
  await click(currentRows(ui)[0],"收藏");
  await flush();
  assert.equal((await getLocal(db)).persona.favoriteTitles[id("one")].title,first.title);
  assert.deepEqual(names(ui),["未保存活動名稱"],"a present favorite is not in the missing shelf");
  const before=await getLocal(db);
  await panel.observe([item("two",first.title,"2026-12-14T09:00:00+08:00")],price,undefined,receipt(2));
  await panel.observe([],price,undefined,receipt(3));
  assert.deepEqual(await getLocal(db),before,"stale and invalid observations cannot manufacture absence");
  await panel.observe([second],price,undefined,receipt(4));
  assert.ok(names(ui).includes(first.title),"stamped newer snapshot without the exact ID surfaces the favorite");
  assert.ok(currentRows(ui)[0].children.some(el=>el.textContent==="收藏"),"same title does not inherit another activity's favorite");
  ui.nodes.get("v3-local-search").value="not present";
  ui.nodes.get("v3-local-search").listeners.input();
  assert.equal(currentRows(ui).length,0);
  assert.equal(shelf(ui).length,2,"normal browse filters never hide the missing shelf");
  const saved=await getLocal(db);
  assert.deepEqual(saved.persona.favoriteTitles,{[id("one")]:{title:first.title,date:first.date,region:"臺北市"}},
    "persist just a last-seen label, not a row/link");
  assert.ok(!JSON.stringify(saved.persona).includes("Do not copy this detail"));
  const cold=makeUI(), coldPanel=makePanel(cold);
  await coldPanel.activate(null,price);
  assert.ok(names(cold).includes(first.title));
  assert.deepEqual(await getLocal(db),saved,"cold shelf rendering is read-only");
  const returned=item("one","回到快照","2026-12-14T11:20:00+08:00");
  await coldPanel.observe([returned],price,undefined,receipt(1));
  assert.deepEqual(names(cold),["未保存活動名稱"]);
  assert.ok(currentRows(cold)[0].children.some(el=>el.textContent==="取消收藏"),"same stable ID reappears still favorited");
  await coldPanel.observe([item("two",first.title,"2026-12-14T11:30:00+08:00")],price,undefined,receipt(2));
  assert.ok(names(cold).includes(returned.title),"use last verified title after a rename");
  const beforeRemoval=await getLocal(db);
  factory.rejectNextWrite();
  await click(find(cold,returned.title),"取消這筆收藏");
  await flush();
  assert.deepEqual(await getLocal(db),beforeRemoval,"failed favorite removal is atomic");
  await click(find(cold,returned.title),"取消這筆收藏");
  await flush();
  const afterRemoval=await getLocal(db);
  assert.deepEqual(afterRemoval.catalog,beforeRemoval.catalog);
  assert.deepEqual(afterRemoval.persona.notices,beforeRemoval.persona.notices);
  assert.deepEqual(afterRemoval.persona.reminders,beforeRemoval.persona.reminders);
  assert.deepEqual(afterRemoval.persona.read,beforeRemoval.persona.read);
  assert.equal(afterRemoval.persona.favorites[id("one")],undefined);
  assert.equal(afterRemoval.persona.favoriteTitles[id("one")],undefined);
  assert.deepEqual(names(cold),["未保存活動名稱"]);
  assert.ok(shelf(cold)[0].children.every(el=>!el.listeners.click),"unknown legacy entry does not offer ambiguous delete");
  const cross=makeUI();
  const onlyEarlier=[item("a","同名收藏",older),
    {...item("b","同名收藏",older), date:"2027-01-03",location:"新北市"},
    item("c","無法   辨識",older),item("d","無法 \u200b辨識",older)];
  // Independent DB for a same-title, multi-ID case.
  const isolated=testFactory(), separate=openDB(isolated);
  const overlap=bindLocalPanel(cross.context.document,{factory:isolated,crypto:webcrypto,
    clock:()=>at,mono:()=>0,arm:()=>assert.fail("favorite shell must not arm")});
  await overlap.activate(onlyEarlier,price,undefined,receipt(1));
  for (let i=0;i<4;i++) await click(currentRows(cross)[i],"收藏");
  await overlap.observe([item("z","新版其他活動",newer)],price,undefined,receipt(2));
  const known=shelf(cross).filter(row=>row.children[0].textContent==="同名收藏");
  assert.equal(known.length,2);
  assert.ok(known.some(row=>row.children[1].textContent.includes("2027-01-02｜先前縣市：臺北市")));
  assert.ok(known.some(row=>row.children[1].textContent.includes("2027-01-03｜先前縣市：新北市")));
  const ambiguous=find(cross,"無法 辨識");
  assert.match(ambiguous.children[2].textContent,/2 筆收藏無法個別辨識/);
  assert.ok(ambiguous.children.every(el=>!el.listeners.click),"opaque IDs must not allow indistinguishable single deletion");
  const overlapDB=await separate;
  const beforeStale=await getLocal(overlapDB);
  for (const [target,label] of [["b",["同名收藏","2027-01-02","臺北市"]],
      ["c",["無法 辨識","2027-01-02","臺北市"]]]) {
    await assert.rejects(savePersonal(overlapDB,{type:"mark",bucket:"favorites",id:id(target),
      enabled:false,fromShelf:true,labelKey:JSON.stringify(label)}),/收藏狀態已變更/);
  }
  assert.deepEqual(await getLocal(overlapDB),beforeStale,"write-side check rejects stale labels and indistinguishable targets");
  await click(known.find(row=>row.children[1].textContent.includes("新北市")),"取消這筆收藏");
  const remaining=(await getLocal(await separate)).persona.favorites;
  assert.deepEqual(remaining,{[id("a")]:true,[id("c")]:true,[id("d")]:true});
  console.log("PASS V3_G04_LOCAL_MISSING_FAVORITE_SHELF_ROLLOVER_AND_COLD_REOPEN");
}

async function testStaleFavoriteCardDoesNotCreateGhost() {
  const {bindLocalPanel,openDB,getLocal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  const factory=testFactory(), db=await openDB(factory);
  const wall=Date.parse("2026-12-14T12:00:00+08:00");
  const item=(id,title,stamp)=>({source_event_id:id,platform:"fixture",title,
    url:"https://example.invalid/"+id,date:"2027-01-02",location:"臺北市",scraped_at:stamp});
  const first="2026-12-14T10:00:00+08:00", second="2026-12-14T11:00:00+08:00";
  const removed=item("gone","舊分頁活動",first), retained=item("kept","保留活動",first);
  const mount=()=>{
    const ui=browserContext(makeClock(),()=>assert.fail("本機收藏不應發送網路請求"));
    return {node:id=>ui.nodes.get("v3-local-"+id),
      panel:bindLocalPanel(ui.context.document,{factory,crypto:webcrypto,clock:()=>wall,mono:()=>0,
        arm:()=>assert.fail("本機收藏不應啟動提醒")})};
  };
  const a=mount(), b=mount(), noPrice=()=>"";
  const receipt=epoch=>({epoch,wall,mono:0});
  const card=(ctx,title)=>ctx.node("rows").children.find(row=>row.children[0].textContent===title);
  const favorite=article=>article.children.find(el=>el.textContent==="收藏");
  await a.panel.activate([removed,retained],noPrice,undefined,receipt(1));
  const staleButton=favorite(card(a,removed.title));
  await b.panel.activate(undefined,noPrice);
  const newest={...retained,title:"更新後的保留活動",scraped_at:second};
  await b.panel.observe([newest],noPrice,undefined,receipt(1));
  assert.ok(card(a,removed.title),"older tab still shows the removed card");
  assert.ok(!card(b,removed.title));
  const before=await getLocal(db);
  await staleButton.listeners.click();
  assert.deepEqual(await getLocal(db),before,"stale add cannot write a ghost favorite or mutate the current snapshot");
  assert.match(a.node("status").textContent,/最新本機清單已不含這筆活動，未加入收藏/);
  assert.ok(!card(a,removed.title),"retry view loads current stored snapshot");
  assert.ok(a.node("missing-favorites").hidden,"no anonymous shelf entry");
  await favorite(card(a,newest.title)).listeners.click();
  const after=await getLocal(db);
  assert.deepEqual(after.catalog,before.catalog);
  const keptId=JSON.stringify(["source","fixture","kept"]);
  assert.deepEqual(Object.keys(after.persona.favorites),[keptId]);
  assert.equal(after.persona.favoriteTitles[keptId].title,newest.title);
  const cold=mount();
  await cold.panel.activate(undefined,noPrice);
  assert.ok(card(cold,newest.title).children.some(el=>el.textContent==="取消收藏"));
  assert.ok(cold.node("missing-favorites").hidden);
  console.log("PASS V3_G04_STALE_TAB_FAVORITE_NO_GHOST");
}

async function testLocalSortControl(html) {
  const {bindLocalPanel,openDB,getLocal,savePersonal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  assert.match(html,/<label for="v3-local-sort">排序<\/label>[\s\S]*?<select id="v3-local-sort" aria-describedby="v3-local-sort-help">/);
  assert.match(html,/<option value="date">活動日期（早到晚）<\/option>/);
  const factory=testFactory();
  const db=await openDB(factory);
  // Populate preferences as a prior version would: no persisted sort or version upgrade.
  await savePersonal(db,{type:"prefs",values:{regions:["臺北市"],types:["展覽"],notices:true}});
  assert.deepEqual((await getLocal(db)).persona.prefs,{regions:["臺北市"],types:["展覽"],notices:true});
  const sample=(id,title,date,location="新北市")=>({source_event_id:id,platform:"fixture",
    url:"https://example.invalid/"+id,title,date,location,type:"展覽",scraped_at:"2026-12-14T00:00:00+08:00"});
  const items=[sample("prefer","Zulu","2027-02-03","臺北市"),sample("date","Bravo","2027-01-02"),
    sample("time","Delta","2027-01-02T09:00:00+08:00"),sample("bad","Alpha","2027-02-30")];
  const noFetch=()=>assert.fail("ordering the local view must not fetch");
  const noTimer=()=>assert.fail("sorting the local view must not arm a timer");
  const mount=ui=>bindLocalPanel(ui.context.document,{factory,crypto:webcrypto,arm:noTimer});
  const titles=ui=>ui.nodes.get("v3-local-rows").children.map(article=>article.children[0].textContent);
  const choose=(ui,value)=>{
    const select=ui.nodes.get("v3-local-sort");
    select.value=value;
    return select.listeners.change();
  };
  const ui=browserContext(makeClock(),noFetch);
  await mount(ui).activate(items,()=>"",null,{epoch:1,wall:Date.now(),mono:0});
  assert.equal(ui.nodes.get("v3-local-sort").value,"preferred");
  assert.deepEqual(titles(ui),["Zulu","Bravo","Delta","Alpha"],"old defaults and date-only display preserved");
  const before=await getLocal(db);
  const retainedId=before.catalog.rows.find(row=>row.title==="Zulu").id;
  await savePersonal(db,{type:"mark",bucket:"favorites",id:retainedId,enabled:true});
  await choose(ui,"date");
  assert.deepEqual(titles(ui),["Bravo","Delta","Zulu","Alpha"],"known early dates first; invalid date remains unknown");
  assert.equal(ui.nodes.get("v3-local-rows").children[0].children[1].textContent.split("｜")[0],"2027-01-02",
    "date-only source label gains no fabricated hour");
  assert.match(ui.nodes.get("v3-local-status").textContent,/排序已儲存/);
  const ordered=await getLocal(db);
  assert.deepEqual(ordered.catalog,before.catalog);
  assert.deepEqual(ordered.persona.prefs,{...before.persona.prefs,sort:"date"});
  assert.equal(ordered.persona.favorites[retainedId],true,"latest independent personal mark survives a sort write");
  for (const key of ["read","reminders","notices"])
    assert.deepEqual(ordered.persona[key],before.persona[key],key+" unchanged by sorting");
  factory.rejectNextWrite();
  await choose(ui,"title");
  assert.match(ui.nodes.get("v3-local-status").textContent,/無法儲存排序/);
  assert.equal(ui.nodes.get("v3-local-sort").value,"date","failed save restores last selection and list");
  assert.deepEqual(titles(ui),["Bravo","Delta","Zulu","Alpha"]);
  assert.deepEqual(await getLocal(db),ordered);
  await choose(ui,"malformed");
  assert.equal(ui.nodes.get("v3-local-sort").value,"date");
  assert.deepEqual(await getLocal(db),ordered);
  const offline=browserContext(makeClock(),noFetch);
  await mount(offline).activate(null,()=>"");
  assert.equal(offline.nodes.get("v3-local-sort").value,"date","fresh offline panel restores committed order");
  assert.deepEqual(titles(offline),titles(ui));
  await choose(offline,"title");
  assert.deepEqual(titles(offline),["Alpha","Bravo","Delta","Zulu"],"title mode is distinct");
  assert.deepEqual((await getLocal(db)).persona.prefs,{...before.persona.prefs,sort:"title"});
  const persisted=await getLocal(db);
  offline.nodes.get("v3-local-regions").selectedOptions=[{value:"新北市"}];
  offline.nodes.get("v3-local-types").selectedOptions=[{value:"展覽"}];
  offline.nodes.get("v3-local-notices").checked=false;
  offline.nodes.get("v3-local-preferences").listeners.submit({preventDefault(){}});
  await flush(); await flush();
  assert.deepEqual((await getLocal(db)).persona.prefs,{regions:["新北市"],types:["展覽"],notices:false,sort:"title"},
    "editing region/category/notice preferences never resets order");
  assert.deepEqual((await getLocal(db)).catalog,persisted.catalog);
  console.log("PASS V3_G04_LOCAL_SORT_CHOOSER_PERSISTENCE_ABORT_AND_OFFLINE");
}

async function testLocalSortSameSnapshot(local) {
  const {bindLocalPanel,openDB,getLocal,savePersonal}=local;
  const {webcrypto}=require('node:crypto');
  const factory=testFactory(),db=await openDB(factory),wall=Date.parse('2026-12-14T12:00:00+08:00');
  const stamp1='2026-12-14T10:00:00+08:00',stamp2='2026-12-14T11:00:00+08:00';
  const item=(id,title,date,stamp)=>({source_event_id:id,platform:'fixture',title,date,location:'臺北市',type:'展覽',
    url:'https://example.invalid/'+id,scraped_at:stamp});
  const removed=item('gone','Removed activity','2027-01-01',stamp1);
  const old=item('kept','Old retained activity','2027-01-02',stamp1);
  const newest={...old,title:'Renewed activity',date:'2027-01-04',scraped_at:stamp2};
  const added={...item('new','Added activity','2027-01-03T10:00:00+08:00',stamp2),published:true,formal_field_pass:true};
  added._formal_field_evidence={date:{role:'EVENT_SHOW_START',decision:'ACCEPTED',source:added.url,source_url:added.url,event_id:'new',value:added.date,observed_at:stamp2}};
  const official=()=>true;
  let fetches=0,timers=0;
  const mount=()=>{const ui=browserContext(makeClock(),()=>{fetches++;assert.fail('no network');});
    return {ui,node:id=>ui.nodes.get('v3-local-'+id),panel:bindLocalPanel(ui.context.document,{factory,crypto:webcrypto,
      clock:()=>wall,mono:()=>0,arm:()=>{timers++;assert.fail('no timer');}})};};
  const a=mount(),b=mount(),receipt=epoch=>({epoch,wall,mono:0}),noPrice=()=>'';
  const titles=ctx=>ctx.node('rows').children.map(row=>row.children[0].textContent);
  const choose=(ctx,value)=>{const n=ctx.node('sort');n.value=value;return n.listeners.change();};
  const allText=n=>[n.textContent,...n.children.flatMap(c=>allText(c))];
  const checks=[],check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  await a.panel.activate([removed,old],noPrice,official,receipt(1));
  await b.panel.activate(undefined,noPrice);
  await b.panel.observe([newest,added],noPrice,official,receipt(1));
  check('stale tab has old list before user action',()=>assert.deepEqual(titles(a),['Removed activity','Old retained activity']));
  check('other tab current list',()=>assert.deepEqual(titles(b),['Added activity','Renewed activity']));
  a.node('rows').children.find(r=>r.children[0].textContent==='Old retained activity').children.find(n=>n.className==='v3-activity-detail').open=true;
  const before=await getLocal(db), keptId=before.catalog.rows.find(row=>row.title===newest.title).id;
  await savePersonal(db,{type:'mark',bucket:'favorites',id:keptId,enabled:true});
  await choose(a,'date');
  const after=await getLocal(db);
  check('sort reads latest catalog and order',()=>assert.deepEqual(titles(a),['Added activity','Renewed activity']));
  check('sort does not show removed row',()=>assert.ok(!titles(a).includes('Removed activity')));
  check('sort latest personal mark appears on corresponding current card',()=>assert.ok(a.node('rows').children.find(r=>r.children[0].textContent==='Renewed activity')?.children.some(n=>n.textContent==='取消收藏')));
  check('latest catalog does not inherit stale tab reminder proof',()=>assert.ok(allText(a.node('rows')).includes('需成功更新清單才能設定。')));
  check('retained same-ID disclosure stays open with new data',()=>assert.equal(a.node('rows').children.find(r=>r.children[0].textContent==='Renewed activity')?.children.find(n=>n.className==='v3-activity-detail')?.open,true));
  check('sort persists requested mode',()=>assert.equal(after.persona.prefs.sort,'date'));
  check('sort keeps latest catalog bytewise',()=>assert.deepEqual(after.catalog,before.catalog));
  check('sort keeps independent favorite',()=>assert.equal(after.persona.favorites[keptId],true));
  check('sort no new notices/read/reminders',()=>{for(const key of ['notices','read','reminders'])assert.deepEqual(after.persona[key],before.persona[key]);});
  check('sort avoids network/timers',()=>assert.deepEqual([fetches,timers],[0,0]));
  factory.rejectNextWrite(); await choose(a,'title');
  check('failed sort save restores persisted mode',()=>assert.equal(a.node('sort').value,'date'));
  check('failed sort retains latest coherent view',()=>assert.deepEqual(titles(a),['Added activity','Renewed activity']));
  const final=await getLocal(db);
  check('failed sort keeps stored state',()=>assert.deepEqual(final,after));
  const defaultResult=await savePersonal(db,{type:'sort',value:'title'});
  check('default savePersonal return contract remains persona',()=>assert.equal(defaultResult.prefs.sort,'title'));
  const paused={key:'prior-pause',rowId:keptId,kind:'show',at:wall+10000,reason:'missing',title:'Prior activity'};
  const legacy=await getLocal(db);factory.setLegacyPersona({...legacy.persona,pausedReminders:[paused]});
  const stale=mount();await stale.panel.activate(undefined,noPrice);
  const button=stale.node('paused-reminders').children[0].children.find(n=>n.textContent==='移除這筆紀錄');
  const finalRow={...newest,title:'Latest activity',scraped_at:'2026-12-14T11:30:00+08:00'};
  await b.panel.observe([finalRow],noPrice,official,receipt(2));
  const priorDismiss=await getLocal(db);
  await button.listeners.click();
  const dismissed=await getLocal(db);
  check('pause dismissal projects same latest catalog',()=>assert.deepEqual(titles(stale),['Latest activity']));
  check('pause dismissal removes only history',()=>assert.deepEqual(dismissed.persona.pausedReminders,[]));
  check('pause dismissal leaves exact latest catalog',()=>assert.deepEqual(dismissed.catalog,priorDismiss.catalog));
  check('pause dismissal no timer or fetch',()=>assert.deepEqual([fetches,timers],[0,0]));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R07_LOCAL_SORT_SAME_SNAPSHOT '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R07_LOCAL_SORT_SAME_SNAPSHOT failures');
}

async function testPendingPreferenceEdits(local) {
  const {bindLocalPanel,openDB,getLocal}=local;
  const {webcrypto}=require('node:crypto');
  const factory=testFactory(),db=await openDB(factory),wall=Date.parse('2026-12-14T12:00:00+08:00');
  const stamp='2026-12-14T10:00:00+08:00', receipt={epoch:1,wall,mono:0};
  const row=(id,type,location)=>({source_event_id:id,platform:'fixture',title:'Fixture '+id,type,location,
    url:'https://example.invalid/event/'+id,date:'2027-01-01',scraped_at:stamp});
  const ui=browserContext(makeClock(),()=>assert.fail('preference edit cannot fetch'));
  const panel=bindLocalPanel(ui.context.document,{factory,crypto:webcrypto,clock:()=>wall,mono:()=>0,arm:()=>assert.fail('preference edit cannot schedule a timer')});
  await panel.activate([row('a','展覽','臺北市'),row('b','音樂','新北市')],()=>'',undefined,receipt);
  const node=id=>ui.nodes.get('v3-local-'+id);
  const select=(id,values)=>{
    const n=node(id);for(const option of n.children)option.selected=values.includes(option.value);
    n.selectedOptions=n.children.filter(option=>option.selected);
  };
  const edit=(regions,types,notices)=>{
    select('regions',regions);select('types',types);node('notices').checked=notices;
    node('preferences').listeners.input({});
  };
  const formValues=()=>({regions:node('regions').children.filter(n=>n.selected).map(n=>n.value),
    types:node('types').children.filter(n=>n.selected).map(n=>n.value),notices:node('notices').checked});
  const submit=()=>node('preferences').listeners.submit({preventDefault(){}});
  const settle=async()=>{for(let i=0;i<8;i++)await flush();};
  const A={regions:['臺北市'],types:['展覽'],notices:true},B={regions:['新北市'],types:['音樂'],notices:false};
  const checks=[],check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  edit(A.regions,A.types,A.notices);submit();
  edit(B.regions,B.types,B.notices);
  await settle();
  const persistedA=await getLocal(db);
  check('earlier submitted settings stored exactly',()=>assert.deepEqual(persistedA.persona.prefs,A));
  check('newer unsaved form values not overwritten by earlier completion',()=>assert.deepEqual(formValues(),B));
  check('status distinguishes newer unsaved edits',()=>assert.match(node('status').textContent,/新變更尚未儲存/));
  // Test browser-like selectedOptions on subsequent submission from the actually rendered choices.
  for(const id of ['regions','types'])node(id).selectedOptions=node(id).children.filter(o=>o.selected);
  submit();await settle();
  const persistedB=await getLocal(db);
  check('second submission persists newer selected values',()=>assert.deepEqual(persistedB.persona.prefs,B));
  check('second submission form matches durable values',()=>assert.deepEqual(formValues(),B));
  check('no catalog mutation across preference submissions',()=>assert.deepEqual(persistedB.catalog,persistedA.catalog));
  check('normal final successful status restored',()=>assert.match(node('status').textContent,/已儲存於此瀏覽器/));
  edit(A.regions,A.types,A.notices);factory.rejectNextWrite();submit();
  const C={regions:['臺北市','新北市'],types:['音樂'],notices:true};edit(C.regions,C.types,C.notices);
  await settle(); const failed=await getLocal(db);
  check('failed older save preserves durable preferences',()=>assert.deepEqual(failed.persona.prefs,persistedB.persona.prefs));
  check('failed older save leaves newer form edits intact',()=>assert.deepEqual(formValues(),C));
  check('failed older save does not falsely claim success',()=>assert.doesNotMatch(node('status').textContent,/已儲存/));
  for(const id of ['regions','types'])node(id).selectedOptions=node(id).children.filter(o=>o.selected);
  submit();await settle();
  const committedC=await getLocal(db);
  check('resubmitting retained edits commits correct settings',()=>assert.deepEqual(committedC.persona.prefs,C));
  check('catalog retained after recovery',()=>assert.deepEqual(committedC.catalog,persistedA.catalog));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R07_PENDING_PREFERENCE_EDITS '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R07_PENDING_PREFERENCE_EDITS failures');
}

async function testOfflineActivityDetails() {
  const {bindLocalPanel,openDB,getLocal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  const factory=testFactory(), db=await openDB(factory);
  const deny=()=>assert.fail("displaying saved details does not fetch or schedule anything");
  const mount=()=>{
    const {context}=browserContext(makeClock(),deny);
    return {node:id=>context.document.getElementById("v3-local-"+id),
      panel:bindLocalPanel(context.document,{factory,crypto:webcrypto,arm:deny})};
  };
  const a={source_event_id:"a",platform:"fixture",url:"https://example.invalid/a",title:"A event",
    location:"臺北市測試場地",type:"展覽",date:"2027-01-02T19:30:00+08:00",scraped_at:"2026-12-14T00:00:00+08:00",
    description:"<b>plain fixture</b>",price:"200",published:true,formal_field_pass:true,golden_accepted:true};
  a._formal_field_evidence={date:{role:"EVENT_SHOW_START",decision:"ACCEPTED",source:a.url,source_url:a.url,
    event_id:"a",value:a.date,observed_at:a.scraped_at}};
  a.detail_evidence=[{role:"SALE_START",decision:"GOLDEN_ACCEPTED",source:a.url,event_id:"a",
    value:"2027-01-01T12:00:00+08:00",observed_at:a.scraped_at}];
  const b={source_event_id:"b",platform:"fixture",url:"https://example.invalid/b",title:"B event",date:"2027-01-03",
    price:"免費",published:true,formal_field_pass:false,detail_evidence:a.detail_evidence};
  const online=mount();
  await online.panel.activate([a,b],r=>r===a?"NT$200（詳官方）":"票價詳官方資訊",s=>s===a.url,{epoch:1,wall:Date.now(),mono:0});
  const initial=await getLocal(db);
  const offline=mount();
  await offline.panel.activate(null,()=>"");
  const activity=title=>offline.node("rows").children.find(row=>row.children[0].textContent===title);
  const disclosure=title=>activity(title).children.find(node=>node.className==="v3-activity-detail");
  const details=disclosure("A event"), unknown=disclosure("B event");
  const read=entry=>{
    const fields=entry.children[1].children, values={};
    for(let i=0;i<fields.length;i+=2) values[fields[i].textContent]=fields[i+1].children[0].textContent;
    return values;
  };
  assert.equal(details.children[0].textContent,"查看活動詳情");
  assert.equal(details.open,false,"initially collapsed");
  assert.equal(read(details)["活動簡介"],"<b>plain fixture</b>");
  assert.equal(read(details)["場地"],"臺北市測試場地");
  assert.equal(read(details)["已核對票價"],"NT$200");
  assert.match(read(details)["可核對的活動開始"],/(19:30|晚上7:30).*臺灣時間/);
  assert.match(read(details)["可核對的售票開始"],/12:00.*臺灣時間/);
  assert.equal(read(unknown)["活動日期／期間（快照所載）"],"2027-01-03");
  for(const field of ["場地","縣市","類別","已核對票價","可核對的活動開始","可核對的售票開始","活動簡介"])
    assert.equal(read(unknown)[field],"未標示","unknown must not imply a time, price or venue");
  assert.match(unknown.children[2].textContent,/即時票況與完整場次未收錄/);
  details.open=true; // Native <details> state is represented explicitly in this model.
  const search=offline.node("search");
  search.value="A"; search.listeners.input();
  assert.equal(disclosure("A event").open,true,"visible disclosure remains open during a redraw");
  assert.equal(activity("B event"),undefined);
  assert.deepEqual(await getLocal(db),initial,"disclosure/search does not change persisted state");
  console.log("PASS V3_G04_OFFLINE_ACTIVITY_DETAILS");
}

async function testLocalDiscoveryFacets(html) {
  const {bindLocalPanel,openDB,getLocal,savePersonal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  assert.match(html,/<label>篩選縣市 <select id="v3-local-filter-region"/);
  assert.match(html,/<label>篩選類別 <select id="v3-local-filter-type"/);
  assert.match(html,/<button id="v3-local-clear-facets" type="button" hidden>清除縣市與類別篩選<\/button>/);
  const factory=testFactory(), db=await openDB(factory);
  await savePersonal(db,{type:"prefs",values:{regions:["新北市"],types:["展覽"],notices:false}});
  await savePersonal(db,{type:"sort",value:"title"});
  const row=(id,title,location,type,day="01")=>({source_event_id:id,platform:"fixture",
    url:"https://example.invalid/"+id,title,location,type,
    date:"2027-02-"+day,scraped_at:"2026-12-14T00:00:00+08:00"});
  const items=[row("a","A 展覽","臺北市","展覽","03"),row("b","B 演出","臺北市","演出"),
    row("c","C 展覽","新北市","展覽"),row("d","D 未知縣市","","展覽"),
    row("e","E 未知類別","臺北市","未標示"),row("f","F 展覽講座","臺北市","展覽講座"),
    row("g","G 展覽","台北市","展覽","02")];
  const denied=()=>assert.fail("discovery facets may neither fetch nor arm a timer");
  const mount=()=>{
    const {context}=browserContext(makeClock(),denied);
    return {node:id=>context.document.getElementById("v3-local-"+id),
      panel:bindLocalPanel(context.document,{factory,crypto:webcrypto,arm:denied})};
  };
  const {node,panel}=mount();
  const titles=(lookup=node)=>lookup("rows").children.map(article=>article.children[0].textContent);
  const choose=(id,value)=>{
    const facet=node("filter-"+id);
    facet.value=value;
    facet.listeners.change();
  };
  const values=id=>node("filter-"+id).children.map(option=>option.value);
  const wall=Date.now();
  await panel.activate(items,()=>"",null,{epoch:1,wall,mono:0});
  const baseline=await getLocal(db);
  assert.equal(titles().length,7,"unknown rows are visible by default");
  assert.deepEqual(values("region"),["","臺北市","新北市"]);
  assert.deepEqual(new Set(values("type")),new Set(["","展覽","演出","展覽講座"]));
  assert.equal(node("clear-facets").hidden,true);
  choose("region","臺北市");
  assert.deepEqual(titles(),["A 展覽","B 演出","E 未知類別","F 展覽講座","G 展覽"]);
  choose("type","展覽");
  assert.deepEqual(titles(),["A 展覽","G 展覽"],"category is exact and saved title order applies");
  choose("type","未標示");
  assert.equal(node("filter-type").value,"展覽","reject unknown/injected change value");
  const match=node("match");
  match.checked=true; match.listeners.input();
  assert.deepEqual(titles(),[],"temporary facets respect the separate stored-preference filter");
  match.checked=false; match.listeners.input();
  const search=node("search");
  search.value="G"; search.listeners.input();
  assert.deepEqual(titles(),["G 展覽"]);
  let focused=false;
  node("filter-region").focus=()=>{focused=true;};
  node("clear-facets").listeners.click();
  assert.equal(focused,true);
  assert.equal(node("clear-facets").hidden,true);
  assert.equal(search.value,"G");
  assert.deepEqual(titles(),["G 展覽"]);
  assert.deepEqual(await getLocal(db),baseline,"no catalog, preference, mark, or notice mutation");
  search.value=""; search.listeners.input();
  choose("region","臺北市"); choose("type","演出");
  assert.deepEqual(titles(),["B 演出"]);
  await panel.observe([{...items[2],scraped_at:"2026-12-14T00:00:01+08:00"}],()=>"",null,{epoch:2,wall:wall+1,mono:1});
  assert.deepEqual(titles(),[],"refresh never silently clears a removed selection");
  assert.equal(node("filter-region").value,"臺北市");
  assert.equal(node("filter-type").children.find(option=>option.value==="演出").textContent,"演出（本版無資料）");
  choose("type","");
  assert.deepEqual(values("type"),["","展覽"],"changing away removes the stale option");
  node("clear-facets").listeners.click();
  assert.deepEqual(titles(),["C 展覽"]);
  choose("region","新北市");
  const cold=mount();
  await cold.panel.activate(null,()=>"");
  assert.equal(cold.node("filter-region").value,"");
  assert.equal(cold.node("filter-type").value,"");
  assert.deepEqual(titles(cold.node),["C 展覽"],"new offline panel uses stored snapshot, not prior tab filters");
  assert.deepEqual((await getLocal(db)).persona,baseline.persona);
  console.log("PASS V3_G04_LOCAL_REGION_AND_CATEGORY_FACETS_NODE_MODEL");
}

async function testLocalCalendarDay(html) {
  const {bindLocalPanel,openDB,getLocal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  assert.match(html,/<input type="date" id="v3-local-filter-day"/);
  const row=(id,date,location="臺北市")=>({source_event_id:id,platform:"fixture",title:id,location,date,
    url:"https://example.invalid/"+id,scraped_at:"2026-12-14T01:00:00+08:00"});
  const exact=row("qualified-show","2027-01-06T16:00:00Z");
  exact.published=true;exact.formal_field_pass=true;
  exact._formal_field_evidence={date:{role:"EVENT_SHOW_START",decision:"ACCEPTED",source:exact.url,
    source_url:exact.url,event_id:exact.source_event_id,value:exact.date,observed_at:exact.scraped_at}};
  const sale=row("sale-only","2027-01-06T16:00:00Z");
  sale.published=true;sale.formal_field_pass=true;sale.golden_accepted=true;
  sale.detail_evidence=[{role:"SALE_START",decision:"GOLDEN_ACCEPTED",source:sale.url,
    event_id:sale.source_event_id,value:sale.date,observed_at:sale.scraped_at}];
  const data=[row("range","2027-01-06 至 2027-01-08"),row("date","2027-01-07"),
    row("elsewhere","2027-01-07","新北市"),row("reversed","2027-01-08 ~ 2027-01-06"),
    row("open-ended","2027-01-06 起"),row("invalid","2027-02-30"),row("unknown",""),
    row("unqualified","2027-01-07T00:00:00+08:00"),exact,sale];
  const deny=()=>assert.fail("calendar filtering must not trigger fetch or reminders");
  const factory=testFactory(),db=await openDB(factory);
  const mount=()=>{
    const {context}=browserContext(makeClock(),deny);
    return {node:id=>context.document.getElementById("v3-local-"+id),
      panel:bindLocalPanel(context.document,{factory,crypto:webcrypto,arm:deny})};
  };
  const {node,panel}=mount();
  const titles=(lookup=node)=>lookup("rows").children.map(article=>article.children[0].textContent).sort();
  const choose=value=>{node("filter-day").value=value;node("filter-day").listeners.change();};
  await panel.activate(data,()=>"",()=>true,{epoch:1,wall:Date.now(),mono:0});
  const initial=await getLocal(db);
  assert.equal(titles().length,data.length);
  assert.equal(node("clear-day").hidden,true);
  choose("2027-01-07");
  assert.deepEqual(titles(),["date","elsewhere","qualified-show","range"]);
  choose("2027-01-06");
  assert.deepEqual(titles(),["range"],"UTC timestamp at Taiwan midnight does not match its UTC calendar date");
  choose("2027-01-08");
  assert.deepEqual(titles(),["range"],"complete range ends inclusively");
  choose("2027-01-09");
  assert.deepEqual(titles(),[]);
  choose("2027-02-30");
  assert.equal(node("filter-day").value,"2027-01-09","invalid filter must not silently broaden results");
  choose("2027-01-07");
  const region=node("filter-region");
  region.value="臺北市";region.listeners.change();
  assert.deepEqual(titles(),["date","qualified-show","range"]);
  node("search").value="qualified";node("search").listeners.input();
  let focused=false;node("filter-day").focus=()=>{focused=true;};
  node("clear-day").listeners.click();
  assert.equal(focused,true);
  assert.equal(region.value,"臺北市");
  assert.deepEqual(titles(),["qualified-show","unqualified"]);
  assert.deepEqual(await getLocal(db),initial);
  choose("2027-01-07");
  const cold=mount();
  await cold.panel.activate(null,()=>"");
  assert.equal(cold.node("filter-day").value,"");
  assert.equal(titles(cold.node).length,data.length);
  assert.deepEqual(await getLocal(db),initial);
  console.log("PASS V3_G04_TAIWAN_ACTIVITY_CALENDAR_DAY_NODE_MODEL");
}

async function testLocalResultPages(html) {
  const {bindLocalPanel,openDB,getLocal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  assert.match(html,/<nav id="v3-local-pages" aria-label="活動結果換頁" hidden>/);
  assert.match(html,/<button id="v3-local-next-page" type="button" aria-controls="v3-local-rows" disabled>下一頁活動/);
  const data=Array.from({length:101},(_,i)=>{
    const id=String(i+1).padStart(3,"0");
    return {source_event_id:id,platform:"fixture",title:"活動 "+id,location:"臺北市",date:"2027-01-07",
      description:i>=99?"遠端頁面":"",scraped_at:"2026-12-14T00:00:00+08:00",url:"https://example.invalid/"+id};
  });
  const factory=testFactory(),db=await openDB(factory);
  const deny=()=>assert.fail("results paging must not fetch or arm reminders");
  const mount=()=>{
    const {context}=browserContext(makeClock(),deny);
    return {node:id=>context.document.getElementById("v3-local-"+id),
      panel:bindLocalPanel(context.document,{factory,crypto:webcrypto,arm:deny})};
  };
  const ids=node=>node("rows").children.map(article=>article.children[0].textContent.split(" ")[1]);
  const ends=node=>[ids(node).length,ids(node).at(0),ids(node).at(-1)];
  const {node,panel}=mount();
  const selectPage=(lookup,id)=>lookup(id).listeners.click();
  let focused=0;
  node("count").focus=()=>{focused++;};
  await panel.activate(data,()=>"",()=>false,{epoch:1,wall:Date.now(),mono:0});
  const baseline=await getLocal(db);
  assert.deepEqual(ends(node),[50,"001","050"]);
  assert.equal(node("count").textContent,"符合 101 筆｜顯示第 1–50 筆");
  assert.equal(node("pages").hidden,false);
  assert.equal(node("previous-page").disabled,true);
  selectPage(node,"previous-page");
  assert.equal(focused,0);
  selectPage(node,"next-page");
  assert.deepEqual(ends(node),[50,"051","100"]);
  assert.equal(node("count").textContent,"符合 101 筆｜顯示第 51–100 筆");
  selectPage(node,"next-page");
  assert.deepEqual(ends(node),[1,"101","101"]);
  assert.equal(node("next-page").disabled,true);
  selectPage(node,"next-page");
  assert.equal(focused,2);
  assert.deepEqual(ends(node),[1,"101","101"]);
  selectPage(node,"previous-page");
  assert.deepEqual(ends(node),[50,"051","100"]);
  node("search").value="遠端頁面";
  node("search").listeners.input();
  assert.deepEqual(ids(node),["100","101"]);
  assert.equal(node("count").textContent,"符合 2 筆｜顯示第 1–2 筆");
  assert.equal(node("pages").hidden,true);
  node("search").value="無符合活動";
  node("search").listeners.input();
  assert.equal(node("count").textContent,"符合 0 筆");
  assert.equal(node("pages").hidden,true);
  node("search").value="";
  node("search").listeners.input();
  assert.deepEqual(ends(node),[50,"001","050"]);
  selectPage(node,"next-page");
  assert.deepEqual(await getLocal(db),baseline,"temporary browsing must not change durable data");
  const cold=mount();
  await cold.panel.activate(null,()=>"");
  assert.deepEqual(ends(cold.node),[50,"001","050"],"new offline tab starts at the first page");
  selectPage(cold.node,"next-page");
  selectPage(cold.node,"next-page");
  assert.deepEqual(ids(cold.node),["101"],"same stored snapshot exposes row 101 offline");
  assert.deepEqual(await getLocal(db),baseline);
  await panel.observe(data.slice(0,75).map(row=>({...row,scraped_at:"2026-12-14T00:00:01+08:00"})),()=>"",()=>false,{epoch:2,wall:Date.now(),mono:0});
  assert.deepEqual(ends(node),[50,"001","050"],"new committed snapshot resets to page one");
  selectPage(node,"next-page");
  assert.deepEqual(ends(node),[25,"051","075"]);
  await panel.observe([data[0],data[0]],()=>"",()=>false,{epoch:3,wall:Date.now(),mono:0});
  assert.deepEqual(ends(node),[25,"051","075"],"rejected update leaves the current page and LKG intact");
  assert.equal((await getLocal(db)).catalog.rows.length,75);
  console.log("PASS V3_G04_LOCAL_RESULT_PAGINATION_OFFLINE_LKG");
}

async function testPaginationTracksResultPreferences() {
  const {bindLocalPanel,openDB,savePersonal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  const factory=testFactory(), db=await openDB(factory);
  const deny=()=>assert.fail("changing test preference inputs must not trigger fetch or timers");
  const {context}=browserContext(makeClock(),deny);
  const node=id=>context.document.getElementById("v3-local-"+id);
  const panel=bindLocalPanel(context.document,{factory,crypto:webcrypto,arm:deny});
  const data=Array.from({length:120},(_,i)=>{
    const id=String(i+1).padStart(3,"0");
    return {source_event_id:id,platform:"fixture",title:"活動 "+id,location:i<60?"臺北市":"新北市",
      date:"2027-01-07",scraped_at:"2026-12-14T00:00:00+08:00",url:"https://example.invalid/"+id};
  });
  const prefs=(region,notices=false)=>savePersonal(db,{type:"prefs",values:{regions:[region],types:[],notices}});
  const first=()=>node("rows").children[0]?.children[0]?.textContent;
  const available=()=>panel.foreground({type:"focus"});
  const next=()=>node("next-page").listeners.click();
  await prefs("臺北市");
  await panel.activate(data,()=>"",()=>false,{epoch:1,wall:Date.now(),mono:0});
  node("match").checked=true;
  node("match").listeners.input();
  next();
  assert.equal(first(),"活動 051");
  assert.equal(node("count").textContent,"符合 60 筆｜顯示第 51–60 筆");
  await prefs("臺北市",true);
  await available();
  assert.equal(first(),"活動 051","notice-only edits must not change the result page");
  await prefs("新北市",true);
  await available();
  assert.equal(first(),"活動 061","equally sized replacement of matching results must start on page one");
  assert.equal(node("count").textContent,"符合 60 筆｜顯示第 1–50 筆");
  node("match").checked=false;
  node("match").listeners.input();
  next();
  assert.equal(first(),"活動 111","matching activities are sorted first");
  await prefs("臺北市",true);
  await available();
  assert.equal(first(),"活動 001","preference ranking changes also reset paging");
  await savePersonal(db,{type:"sort",value:"date"});
  await available();
  next();
  assert.equal(first(),"活動 051");
  await prefs("新北市");
  await available();
  assert.equal(first(),"活動 051","date sort without matching filter does not use preferences");
  console.log("PASS V3_G04_PAGINATION_FOLLOWS_EFFECTIVE_MATCH_AND_ORDER");
}

async function testLocalPreferenceReasons(html) {
  const {bindLocalPanel,openDB,getLocal,savePersonal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  assert.match(html,/<input id="v3-local-match" type="checkbox" aria-describedby="v3-local-match-help">只看符合偏好/);
  assert.match(html,/<button id="v3-local-clear-match" type="button" hidden>取消只看符合偏好<\/button>/);
  const factory=testFactory(), db=await openDB(factory);
  let focusRestored=0;
  const sample=(id,title,location,type)=>({source_event_id:id,platform:"fixture",
    url:"https://example.invalid/"+id,title,location,type,
    date:"2027-02-01",scraped_at:"2026-12-14T00:00:00+08:00"});
  const items=[sample("both","雙條件","臺北市","展覽"),sample("city","只符合縣市","臺北市","演出"),
    sample("type","只符合同類","新北市","展覽"),sample("missing","缺少類別","臺北市",""),
    sample("unlocated","缺少縣市","","展覽")];
  const noFetch=()=>assert.fail("matching explanations must not fetch");
  const mount=()=>browserContext(makeClock(),noFetch);
  const panel=ui=>bindLocalPanel(ui.context.document,{factory,crypto:webcrypto});
  const node=(ui,id)=>ui.context.document.getElementById("v3-local-"+id);
  const rows=ui=>Object.fromEntries(node(ui,"rows").children.map(a=>[a.children[0].textContent,
    a.children.find(e=>e.textContent?.startsWith("符合偏好："))?.textContent??null]));
  const enable=(ui,id,value)=>{const n=node(ui,id); n.checked=value; n.listeners.input();};
  const ui=mount(), livePanel=panel(ui);
  await livePanel.activate(items,()=>"",null,{epoch:1,wall:Date.now(),mono:0});
  assert.equal(Object.keys(rows(ui)).length,5);
  assert.ok(Object.values(rows(ui)).every(reason=>reason===null));
  assert.match(node(ui,"match-help").textContent,/尚未儲存偏好/);
  enable(ui,"match",true);
  assert.match(node(ui,"count").textContent,/符合 0 筆/);
  assert.equal(node(ui,"clear-match").hidden,false);
  const beforeClear=await getLocal(db);
  node(ui,"match").focus=()=>focusRestored++;
  node(ui,"clear-match").listeners.click();
  assert.equal(focusRestored,1);
  assert.equal(node(ui,"clear-match").hidden,true);
  assert.deepEqual(await getLocal(db),beforeClear,"clearing only the view filter writes nothing");

  const saved=async (regions,types)=>{
    node(ui,"regions").selectedOptions=regions.map(value=>({value}));
    node(ui,"types").selectedOptions=types.map(value=>({value}));
    node(ui,"preferences").listeners.submit({preventDefault(){}});
    await livePanel.foreground();
  };
  await saved(["臺北市"],["展覽"]);
  assert.deepEqual(rows(ui),{"雙條件":"符合偏好：縣市 臺北市、類別 展覽","只符合縣市":null,
    "只符合同類":null,"缺少類別":null,"缺少縣市":null},"reasons require the same complete match as the filter");
  assert.ok(node(ui,"types").children.every(option=>option.value!=="未標示"));
  enable(ui,"match",true);
  assert.deepEqual(Object.keys(rows(ui)),["雙條件"]);
  const search=node(ui,"search");
  search.value="只符合縣市";
  search.listeners.input();
  enable(ui,"favorite",true);
  assert.match(node(ui,"match-help").textContent,/其他篩選條件沒有結果/);
  const keep=await getLocal(db);
  node(ui,"clear-match").listeners.click();
  assert.equal(search.value,"只符合縣市");
  assert.equal(node(ui,"favorite").checked,true);
  assert.match(node(ui,"count").textContent,/符合 0 筆/);
  assert.deepEqual(await getLocal(db),keep);
  search.value=""; search.listeners.input(); enable(ui,"favorite",false);

  const offline=mount();
  await panel(offline).activate(null,()=>"");
  assert.equal(rows(offline)["雙條件"],"符合偏好：縣市 臺北市、類別 展覽");
  await saved(["高雄市"],["展覽"]);
  enable(ui,"match",true);
  assert.match(node(ui,"match-help").textContent,/本機快照沒有符合已儲存偏好/);
  enable(ui,"match",false);
  await saved(["臺北市"],[]);
  assert.equal(rows(ui)["缺少類別"],"符合偏好：縣市 臺北市","do not invent a category to explain a real region match");
  assert.equal(rows(ui)["缺少縣市"],null);
  await saved([],["展覽"]);
  assert.equal(rows(ui)["缺少縣市"],"符合偏好：類別 展覽");
  assert.equal(rows(ui)["缺少類別"],null);

  // Previously saved placeholders stay stored on read but cannot match, broaden
  // the region constraint, or create a preference-discovery notice.
  const legacy=(await getLocal(db)).persona;
  legacy.prefs={regions:["臺北市"],types:["未標示"],notices:true};
  await new Promise(resolve=>{
    const t=db.transaction("kv","readwrite");
    t.objectStore("kv").put(legacy,"persona"); t.oncomplete=resolve;
  });
  const legacyUI=mount();
  const legacyPanel=panel(legacyUI);
  await legacyPanel.activate(null,()=>"");
  assert.ok(Object.values(rows(legacyUI)).every(reason=>reason===null));
  enable(legacyUI,"match",true);
  assert.match(node(legacyUI,"match-help").textContent,/沒有可核對的名稱/);
  assert.deepEqual((await getLocal(db)).persona.prefs,legacy.prefs,"read does not migrate legacy prefs");
  const newer=sample("new","新的缺少類別","臺北市","");
  await legacyPanel.observe([...items,newer].map(item=>({...item,scraped_at:"2026-12-15T00:00:00+08:00"})),
    ()=>"",null,{epoch:1,wall:Date.now(),mono:0});
  assert.deepEqual((await getLocal(db)).persona.notices,legacy.notices,"missing metadata is not a discovery reason");
  console.log("PASS V3_G04_LOCAL_PREFERENCE_EXPLANATIONS_AND_EMPTY_FILTER_STATES");
}



async function testUnreadNoticeInbox(html) {
  const {bindLocalPanel,openDB,getLocal}=require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  assert.match(html,/<label for="v3-local-inbox-filter">通知篩選<\/label>[\s\S]*?<option value="unread">未讀<\/option>/);
  assert.match(html,/<p id="v3-local-inbox-count" role="status">/);
  const f=testFactory(), db=await openDB(f);
  const persona=(await getLocal(db)).persona;
  persona.notices.old={id:"old",title:"較早售票",read:false,created:1,kind:"sale",at:1};
  for(let i=0;i<51;i++)
    persona.notices["read-"+i]={id:"read-"+i,title:"較新已讀 "+i,read:true,created:i+2};
  await new Promise(resolve=>{
    const t=db.transaction("kv","readwrite");
    t.objectStore("kv").put(persona,"persona"); t.oncomplete=resolve;
  });
  const mount=()=>browserContext(makeClock(),()=>assert.fail("inbox filtering must not fetch"));
  const ui=mount(), panel=bindLocalPanel(ui.context.document,{factory:f,crypto:webcrypto});
  const n=(id,u=ui)=>u.context.document.getElementById("v3-local-"+id);
  await panel.activate(null,()=>"");
  assert.equal(n("inbox").children.length,50);
  assert.ok(n("inbox").children.every(row=>!row.textContent.includes("較早售票")));
  assert.match(n("inbox-count").textContent,/未讀 1 筆｜本機共 52 筆｜顯示 50 筆/);
  assert.match(n("reminders").children[0].textContent,/沒有待提醒/);
  const before=await getLocal(db);
  n("inbox-filter").value="unread";
  n("inbox-filter").listeners.change();
  assert.equal(n("inbox").children.length,1);
  const notice=n("inbox").children[0];
  assert.match(notice.textContent,/售票開始提醒｜未讀｜較早售票/);
  assert.match(n("inbox-count").textContent,/未讀 1 筆｜本機共 52 筆｜顯示 1 筆/);
  assert.deepEqual(await getLocal(db),before,"the filter only changes this view");
  notice.children[0].listeners.click();
  await panel.foreground();
  assert.match(n("inbox").children[0].textContent,/沒有未讀通知/);
  assert.match(n("inbox-count").textContent,/未讀 0 筆｜本機共 52 筆｜顯示 0 筆/);
  const after=await getLocal(db);
  assert.equal(after.persona.notices.old.read,true);
  assert.equal(Object.keys(after.persona.notices).length,52);
  assert.deepEqual(after.persona.reminders,before.persona.reminders);
  assert.deepEqual(after.persona.read,before.persona.read,"reading a notice does not mark the activity");
  const offline=mount();
  await bindLocalPanel(offline.context.document,{factory:f,crypto:webcrypto}).activate(null,()=>"");
  assert.match(n("inbox-count",offline).textContent,/未讀 0 筆｜本機共 52 筆｜顯示 50 筆/);
  console.log("PASS V3_G05_INBOX_UNREAD_BEFORE_DISPLAY_CAP");
}

async function testLocalReminderProofBinding(local) {
  const {bindLocalPanel,openDB,getLocal}=local;
  const {webcrypto}=require('node:crypto');
  const wall=Date.parse('2030-01-04T12:00:00+08:00'), stamp='2030-01-04T10:00:00+08:00';
  const nextStamp='2030-01-04T11:00:00+08:00', start='2030-01-06T19:30:00+08:00';
  const source='https://fixture.invalid/program/1';
  const item={title:'Fixture old',platform:'fixture',source_event_id:'1',url:source,date:start,location:'臺北市',type:'展覽',
    scraped_at:stamp,published:true,formal_field_pass:true,
    _formal_field_evidence:{date:{role:'EVENT_SHOW_START',decision:'ACCEPTED',source,source_url:source,event_id:'1',value:start,observed_at:stamp}}};
  const price=()=>'',official=u=>u===source,receipt=epoch=>({epoch,wall,mono:0});
  const checks=[],check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  let fetches=0,timers=0;
  async function scenario() {
    const factory=testFactory(),db=await openDB(factory);
    const mount=()=>{const ui=browserContext(makeClock(),()=>{fetches++;assert.fail('no network');});
      return {node:id=>ui.nodes.get('v3-local-'+id),panel:bindLocalPanel(ui.context.document,{factory,crypto:webcrypto,
        clock:()=>wall,mono:()=>0,arm:()=>{timers++;assert.fail('no timer');}})};};
    const a=mount(),b=mount();
    await a.panel.activate([item],price,official,receipt(1)); await b.panel.activate(undefined,price);
    return {a,b,db};
  }
  const deep=(n,match)=>match(n)?n:n.children.map(c=>deep(c,match)).find(Boolean);
  const find=(ctx,name)=>deep(ctx.node('rows'),n=>n.textContent===name);
  const enable=ctx=>find(ctx,'設定活動開始提醒');
  const mustEnable=ctx=>{const b=enable(ctx);if(!b)throw Error('fixture reminder button missing');return b;};
  const newer={...item,title:'Fixture newer',scraped_at:nextStamp};
  const viaFavorite=await scenario();
  const a=viaFavorite.a,b=viaFavorite.b;
  const favorite=find(a,'收藏');
  check('own fresh observation initially authorizes reminder',()=>assert.ok(enable(a)));
  await b.panel.observe([newer],price,official,receipt(1));
  await favorite.listeners.click();
  check('favorite adoption displays new catalog',()=>assert.ok(find(a,newer.title)));
  check('new catalog from other tab must not inherit prior proof',()=>assert.ok(!enable(a)&&find(a,'需成功更新清單才能設定。')));
  const favored=await getLocal(viaFavorite.db);
  check('favorite operation itself persists',()=>assert.equal(Object.keys(favored.persona.favorites).length,1));
  await a.panel.observe([newer],price,official,receipt(2));
  check('fresh observation of same stored version reauthorizes',()=>assert.ok(enable(a)));
  const viaForeground=await scenario();
  const old=await getLocal(viaForeground.db);
  const stampOnly={...item,scraped_at:nextStamp};
  await viaForeground.b.panel.observe([stampOnly],price,official,receipt(1));
  const updated=await getLocal(viaForeground.db);
  check('fixture changes only feedStamp not catalog version',()=>{assert.equal(updated.catalog.version,old.catalog.version);assert.ok(updated.catalog.feedStamp>old.catalog.feedStamp);});
  await viaForeground.a.panel.foreground();
  check('foreground adopts new feedStamp and retires proof',()=>assert.ok(!enable(viaForeground.a)&&find(viaForeground.a,'需成功更新清單才能設定。')));
  await viaForeground.a.panel.observe([stampOnly],price,official,receipt(2));
  check('stamp-only own observation reauthorizes',()=>assert.ok(enable(viaForeground.a)));
  const staleClick=await scenario(),button=mustEnable(staleClick.a);
  await staleClick.b.panel.observe([newer],price,official,receipt(1));
  const before=await getLocal(staleClick.db);
  await button.listeners.click();
  const after=await getLocal(staleClick.db);
  check('stale click before adoption cannot arm against new version',()=>assert.deepEqual(after.persona.reminders,before.persona.reminders));
  check('stale click keeps current catalog unchanged',()=>assert.deepEqual(after.catalog,before.catalog));
  check('stale click refreshes local view with retired proof',()=>assert.ok(find(staleClick.a,newer.title)&&!enable(staleClick.a)));
  const valid=await scenario(); await valid.a.panel.observe([item],price,official,receipt(2));
  await mustEnable(valid.a).listeners.click();
  const armed=await getLocal(valid.db);
  check('valid current proof arms reminder normally',()=>assert.equal(Object.keys(armed.persona.reminders).length,1));
  const stampClick=await scenario(),stampButton=mustEnable(stampClick.a);
  await stampClick.b.panel.observe([stampOnly],price,official,receipt(1));
  await stampButton.listeners.click();
  const stampAfter=await getLocal(stampClick.db);
  check('stale click same version new stamp cannot arm',()=>assert.deepEqual(stampAfter.persona.reminders,{}));
  const fenced=await scenario(),fencedButton=mustEnable(fenced.a);
  const pending=fencedButton.listeners.click();queueMicrotask(()=>fenced.a.panel.beginObservation(2));await pending;
  const fencedAfter=await getLocal(fenced.db);
  check('observation fenced while transaction pending cannot arm',()=>assert.deepEqual(fencedAfter.persona.reminders,{}));
  check('no network or timer added',()=>assert.deepEqual([fetches,timers],[0,0]));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R06_LOCAL_REMINDER_PROOF_BINDING '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R06_LOCAL_REMINDER_PROOF_BINDING failures');
}

async function testLocalDueReminders() {
  const {openDB,getLocal,commitVersion,savePersonal,scanReminders,projectFormalRows,bindLocalPanel}=
    require("../../docs/pwa-freshness.js").v3Local;
  const {webcrypto}=require("node:crypto");
  const official="https://fixture.invalid/program/1";
  const source=u=>u===official;
  const price=()=>"";
  const start="2030-01-06T19:30:00+08:00", sale="2030-01-05T12:00:00+08:00";
  const observed="2030-01-04T12:00:00+08:00", now=Date.parse(observed);
  const showReceipt={role:"EVENT_SHOW_START",decision:"ACCEPTED",source:official,source_url:official,event_id:"1",
    value:start,observed_at:observed};
  const saleReceipt={role:"SALE_START",decision:"GOLDEN_ACCEPTED",source:official,event_id:"1",value:sale,observed_at:observed};
  const item={published:true,formal_field_pass:true,golden_accepted:true,url:official,platform:"fixture",
    source_event_id:"1",title:"提醒樣本",location:"臺北市",type:"展覽",date:start,scraped_at:observed,
    _formal_field_evidence:{date:showReceipt},detail_evidence:[saleReceipt]};
  const projection=(x,s=source,wall=Date.parse(x.scraped_at))=>projectFormalRows([x],price,s,wall);
  const row=projection(item).rows[0];
  const show={kind:"show",at:Date.parse(start)}, ticket={kind:"sale",at:Date.parse(sale)};
  assert.deepEqual(row.reminders,[show,ticket]);
  assert.deepEqual(projection({...item,published:false}).rows[0].reminders,[]);
  assert.deepEqual(projection({...item,formal_field_pass:false}).rows[0].reminders,[]);
  assert.deepEqual(projection(item,()=>false).rows[0].reminders,[]);
  assert.throws(()=>projection({...item,_candidate:true}),/候選資料/);
  for (const date of ["2030-01-06","2030-01-06 19:30","2030-01-06T19:30",
    "2030-02-30T19:30:00Z","2030-01-06T19:30-00:00","2030-01-06T19:30+14:59"]) {
    assert.deepEqual(projection({...item,date,_formal_field_evidence:{date:{...showReceipt,value:date}},
      detail_evidence:[{...saleReceipt,value:date}]}).rows[0].reminders,[],date);
  }
  for (const receipt of [{...showReceipt,event_id:"other"},{...showReceipt,source_url:"https://other.invalid/"},
    {...showReceipt,role:"VENUE_EVENT_DATE"},{...showReceipt,decision:"REVIEW"},
    {...showReceipt,observed_at:"2030-01-04"}])
    assert.deepEqual(projection({...item,_formal_field_evidence:{date:receipt}}).rows[0].reminders,[ticket]);
  for (const other of [{...saleReceipt,value:"2030-01-05T13:00:00+08:00"},{...saleReceipt,value:"日期待確認"},
    {...saleReceipt,source:"https://other.invalid/"}]) {
    assert.deepEqual(projection({...item,detail_evidence:[saleReceipt,other]}).rows[0].reminders,[show]);
  }
  assert.deepEqual(projection({...item,golden_accepted:false}).rows[0].reminders,[show]);
  for (const read of [{...saleReceipt,event_id:undefined},{...saleReceipt,event_id:"other"},
    {...saleReceipt,observed_at:"2099-01-01T00:00:00Z"}])
    assert.deepEqual(projection({...item,detail_evidence:[read]}).rows[0].reminders,[show]);
  assert.deepEqual(projection({...item,_formal_field_evidence:{date:{...showReceipt,observed_at:"2099-01-01T00:00:00Z"}}}).rows[0].reminders,[ticket]);
  assert.deepEqual(projection(item,source,now-6000).rows[0].reminders,[],"future-dated formal snapshot is not a clock proof");
  const key=p=>JSON.stringify(["reminder",row.id,p.kind,p.at]);
  const f=testFactory(), db=await openDB(f);
  const initial={...projection(item),version:"original"};
  const initialProof={version:initial.version,feedStamp:initial.feedStamp};
  await commitVersion(db,initial,null,now);
  const mark=(p,enabled=true)=>({type:"reminder",id:row.id,source:official,key:key(p),enabled});
  const past=await scanReminders(db,ticket.at+1000,initialProof);
  assert.deepEqual(past.persona.notices,{},"qualified is not opted in");
  await assert.rejects(savePersonal(db,mark(ticket),ticket.at),/到期/);
  await assert.rejects(savePersonal(db,{...mark(show),source:"https://other.invalid/"},now),/來源/);
  await savePersonal(db,mark(show),now);
  await savePersonal(db,mark(ticket),now);
  await savePersonal(db,mark(show,false),now);
  assert.equal(Object.keys((await getLocal(db)).persona.reminders).length,1);
  const d2=await openDB(f);
  assert.deepEqual((await scanReminders(d2,ticket.at-1,initialProof)).persona.notices,{});
  assert.deepEqual((await scanReminders(d2,ticket.at,{...initialProof,version:"stale"})).persona.notices,{});
  assert.deepEqual((await scanReminders(d2,ticket.at,initialProof,()=>false)).persona.notices,{});
  f.rejectNextWrite();
  await assert.rejects(scanReminders(d2,ticket.at,initialProof),/quota/);
  assert.ok((await getLocal(db)).persona.reminders[key(ticket)],"abort cannot spend a due reminder");
  const due=await scanReminders(d2,ticket.at,initialProof);
  assert.equal(due.persona.pausedReminders,undefined,"normal due reminder is not a pause");
  assert.equal(due.persona.notices[key(ticket)].kind,"sale");
  assert.equal(due.persona.reminders[key(ticket)],undefined);
  await savePersonal(db,{type:"noticeRead",id:key(ticket)},ticket.at);
  assert.equal((await scanReminders(d2,ticket.at+1,initialProof)).persona.notices[key(ticket)].read,true);
  assert.equal(Object.keys((await getLocal(db)).persona.notices).length,1);
  await savePersonal(db,mark(show),ticket.at);
  const changed="2030-01-06T21:00:00+08:00", edited=projection({...item,date:changed,
    scraped_at:"2030-01-05T13:00:00+08:00",_formal_field_evidence:{date:{...showReceipt,value:changed}}});
  await commitVersion(db,{...edited,version:"changed"},"original",ticket.at);
  assert.equal(Object.keys((await scanReminders(d2,show.at,{version:"changed",feedStamp:edited.feedStamp})).persona.reminders).length,0,"revised time cancels older intent");
  let paused=(await getLocal(db)).persona.pausedReminders;
  assert.deepEqual(paused.map(p=>[p.kind,p.at,p.reason]),[["show",show.at,"changed"]]);
  assert.equal(Object.keys((await getLocal(db)).persona.notices).length,1,"no inferred replacement reminder");
  const editPoint={kind:"show",at:Date.parse(changed)};
  await savePersonal(db,mark(editPoint),show.at);
  assert.equal(Object.keys((await scanReminders(db,editPoint.at+86400001,{version:"changed",feedStamp:edited.feedStamp})).persona.reminders).length,0);
  paused=(await getLocal(db)).persona.pausedReminders;
  assert.deepEqual(paused.map(p=>p.reason),["elapsed","changed"]);
  assert.equal(Object.keys((await getLocal(db)).persona.notices).length,1,"old reminders expire, don't fire");
  assert.equal((await getLocal(db)).catalog.version,"changed","reminders do not write catalog");

  const missingDB=await openDB(testFactory());
  await commitVersion(missingDB,initial,null,now);
  await savePersonal(missingDB,mark(show),ticket.at);
  const other=projection({...item,source_event_id:"2",title:"其他活動",location:"其他場地"});
  assert.notEqual(other.rows[0].id,row.id,"fixture uses a distinct stable ID");
  const removal={...other,feedStamp:initial.feedStamp+1,version:"removed"};
  await commitVersion(missingDB,removal,"original",ticket.at);
  assert.ok((await scanReminders(missingDB,show.at,initialProof)).persona.reminders[key(show)],
    "old proof must not pause the saved intention");
  const removed=await scanReminders(missingDB,show.at,{version:"removed",feedStamp:removal.feedStamp});
  assert.deepEqual(removed.persona.reminders,{});
  assert.deepEqual(removed.persona.notices,{});
  assert.deepEqual(removed.persona.pausedReminders.map(p=>[p.reason,p.title]),[["missing",row.title]]);
  await savePersonal(missingDB,{type:"pauseDismiss",key:key(show)},show.at);
  assert.deepEqual((await getLocal(missingDB)).persona.pausedReminders,[]);
  assert.equal((await getLocal(missingDB)).catalog.version,"removed");

  // Actual DOM/IndexedDB binding. A closed/cold panel must never fire a
  // cached old schedule when a later successful reschedule was delivered.
  let testNow=now, elapsed=0, pending;
  const ui=browserContext(makeClock(),()=>assert.fail("reminders must not fetch"));
  const local=testFactory();
  const listeners={};
  const view={navigator:{onLine:true},addEventListener:(name,fn)=>{listeners[name]=fn;}};
  const opts={factory:local,crypto:webcrypto,view,clock:()=>testNow,
    mono:()=>elapsed,arm:(fn,ms)=>{pending={fn,ms};return 1;},clear:()=>{pending=undefined;}};
  const sample=epoch=>({epoch,wall:testNow,mono:elapsed});
  const move=(wall,mono)=>{testNow+=wall;elapsed+=mono;};
  ui.context.document.visibilityState="visible";
  const panel=bindLocalPanel(ui.context.document,opts);
  await panel.foreground();
  assert.equal(local.opens(),0);
  await panel.activate([item],price,source,sample(1));
  const getOptions=()=>ui.nodes.get("v3-local-rows").children[0].children
    .find(box=>box.className==="v3-reminder-options").children;
  const labels=option=>option.children.map(child=>child.textContent);
  const [saleChoice,showChoice]=getOptions();
  assert.deepEqual([saleChoice.children[0].textContent,showChoice.children[0].textContent],[
    "售票開始提醒","活動開始提醒"]);
  assert.match(labels(saleChoice)[1],/臺灣時間｜來源：fixture/);
  assert.equal(labels(saleChoice)[2],"設定售票開始提醒");
  assert.equal(labels(showChoice)[2],"設定活動開始提醒");
  saleChoice.children[2].listeners.click();
  await panel.foreground();
  const uiDB=await openDB(local);
  assert.equal((await getLocal(uiDB)).persona.reminders[key(ticket)].kind,"sale",
    "the sale control must not arm an activity-start reminder");
  assert.equal((await getLocal(uiDB)).persona.reminders[key(show)],undefined);
  assert.match(labels(getOptions()[0])[2],/待提醒（已設定）/);
  getOptions()[0].children[3].listeners.click();
  await panel.foreground();
  assert.deepEqual((await getLocal(uiDB)).persona.reminders,{});
  await savePersonal(uiDB,mark(show),testNow);
  panel.suspend();
  move(60,60);
  const updated={...item,date:changed,scraped_at:new Date(testNow).toISOString(),
    _formal_field_evidence:{date:{...showReceipt,value:changed}}};
  await panel.observe([updated],price,source,sample(2));
  assert.equal((await getLocal(uiDB)).catalog.rows[0].date,changed,
    "latest accepted static read applies even with closed panel");
  assert.equal(Object.keys((await getLocal(uiDB)).persona.reminders).length,0);
  move(show.at-testNow,show.at-testNow);
  const reopened=bindLocalPanel(ui.context.document,opts);
  await reopened.foreground({persisted:true});
  assert.equal(Object.keys((await getLocal(uiDB)).persona.notices).length,0,"offline cold view cannot post a reminder");

  // Real scheduled callback in this model, armed from a new accepted
  // observation; no UI gesture/background work is required at due time.
  const wallISO=()=>new Date(testNow).toISOString();
  const nearAt=testNow+15000, near=new Date(nearAt).toISOString();
  const nearItem={...updated,scraped_at:wallISO(),
    detail_evidence:[{...saleReceipt,value:near,observed_at:wallISO()}]};
  await reopened.activate([nearItem],price,source,sample(3));
  const pausedNode=ui.nodes.get("v3-local-paused-reminders");
  assert.match(pausedNode.children[0].textContent,/已核對的時間已變更；請到活動重新設定/);
  assert.equal(pausedNode.children[0].children[0].textContent,"移除這筆紀錄");
  pausedNode.children[0].children[0].listeners.click();
  await reopened.foreground();
  assert.match(pausedNode.children[0].textContent,/沒有暫停的提醒/);
  assert.deepEqual((await getLocal(uiDB)).persona.notices,{});
  const point={kind:"sale",at:nearAt};
  await savePersonal(uiDB,mark(point),testNow);
  await reopened.foreground();
  assert.equal(pending.ms,15000);
  move(15000,15000);
  const fire=pending.fn;
  fire();
  await reopened.foreground();
  assert.match(ui.nodes.get("v3-local-reminder-count").textContent,/1 筆未讀/);
  const arrival=ui.nodes.get("v3-local-inbox").children[0];
  assert.match(arrival.textContent,/售票開始提醒｜未讀/);
  assert.match(labels(getOptions()[0]).join(" "),/已記錄（未讀）/);
  assert.equal(arrival.children[0].textContent,"通知標為已讀");
  assert.ok(ui.nodes.get("v3-local-rows").children[0].children.some(b=>b.textContent==="活動標為已讀"));
  arrival.children[0].listeners.click();
  await reopened.foreground();
  assert.match(ui.nodes.get("v3-local-inbox").children[0].textContent,/售票開始提醒｜已讀/);
  assert.match(labels(getOptions()[0]).join(" "),/已記錄（已讀）/);
  assert.equal(Object.keys((await getLocal(uiDB)).persona.notices).length,1);

  // Warm-to-offline must cancel an armed timer, including a callback that
  // was already dequeued. Signal-only reconnection can't restore the proof.
  const laterSale = at => ({...nearItem,scraped_at:wallISO(),
    detail_evidence:[{...saleReceipt,value:new Date(at).toISOString(),observed_at:wallISO()}]});
  const lossTarget=testNow+20000, lossPoint={kind:"sale",at:lossTarget};
  await reopened.observe([laterSale(lossTarget)],price,source,sample(4));
  await savePersonal(uiDB,mark(lossPoint),testNow);
  await reopened.foreground();
  const queued=pending.fn;
  view.navigator.onLine=false;
  listeners.offline();
  assert.equal(pending,undefined);
  move(20000,20000);
  queued();
  await reopened.foreground();
  view.navigator.onLine=true;
  await reopened.foreground();
  assert.equal(Object.keys((await getLocal(uiDB)).persona.notices).length,1);
  assert.ok((await getLocal(uiDB)).persona.reminders[key(lossPoint)],"loss is not a spent attempt");
  await reopened.observe([laterSale(lossTarget)],price,source,sample(4));
  assert.equal(Object.keys((await getLocal(uiDB)).persona.notices).length,1,"offline fenced even a late old read");
  await reopened.observe([laterSale(lossTarget)],price,source,sample(5));
  assert.equal(Object.keys((await getLocal(uiDB)).persona.notices).length,2,
    "new fresh read can catch up exactly once");

  // A new read cancels an otherwise due timer. Subthreshold wall-clock
  // jitter is tolerated but cannot make the monotonic threshold arrive early.
  move(1,1);
  const shifted=testNow+20000;
  await reopened.observe([laterSale(shifted)],price,source,sample(6));
  await savePersonal(uiDB,mark({kind:"sale",at:shifted}),testNow);
  await reopened.foreground();
  assert.equal(pending.ms,20000);
  reopened.beginObservation(7);
  assert.equal(pending,undefined,"pending read fenced the previous timer synchronously");
  move(1000,1000);
  await reopened.observe([laterSale(shifted)],price,source,sample(7));
  assert.equal(pending.ms,19000);
  move(17000,17000);
  move(4900,0);
  await reopened.foreground();
  assert.equal(pending.ms,2000,"small forward clock step must arm the remaining conservative delay");
  assert.equal(Object.keys((await getLocal(uiDB)).persona.notices).length,2);
  move(-4900,0);
  move(20000,0);
  const drift=pending.fn;
  pending=undefined;
  drift();
  await reopened.foreground();
  assert.equal(Object.keys((await getLocal(uiDB)).persona.notices).length,2,
    "device forward jump must not consume future local reminder");
  assert.ok((await getLocal(uiDB)).persona.reminders[key({kind:"sale",at:shifted})]);
  move(-20000,0);
  await reopened.foreground();
  assert.equal(pending,undefined,"rollback does not silently re-enable a drifted session");
  assert.match(labels(getOptions()[0]).join(" "),/待提醒（需成功更新清單才會記錄）/);
  assert.doesNotMatch(labels(getOptions()[1]).join(" "),/設定活動開始提醒/);

  // Separate opt-in panel: an already-passed or missing sale must not vanish
  // and make the future activity-start control look like a sale control.
  const safeUI=browserContext(makeClock(),()=>assert.fail("status display must not fetch"));
  let safeNow=ticket.at-1000, safeElapsed=0;
  const safeApp=bindLocalPanel(safeUI.context.document,{factory:testFactory(),crypto:webcrypto,view,
    clock:()=>safeNow,mono:()=>safeElapsed,arm:()=>assert.fail("no reminder is armed"),clear:()=>{}});
  const optionsOf=()=>safeUI.nodes.get("v3-local-rows").children[0].children
    .find(box=>box.className==="v3-reminder-options").children;
  const readProof=epoch=>({epoch,wall:safeNow,mono:safeElapsed});
  await safeApp.activate([item],price,source,readProof(1));
  const saleBeforeDeadline=optionsOf()[0].children[2];
  assert.equal(saleBeforeDeadline.textContent,"設定售票開始提醒");
  safeNow+=2000; safeElapsed+=2000;
  saleBeforeDeadline.listeners.click();
  await safeApp.foreground();
  assert.match(safeUI.nodes.get("v3-local-status").textContent,/售票開始時刻已過.*不代表已售完/);
  assert.match(labels(optionsOf()[0]).join(" "),/售票開始時刻已過.*不代表已售完/);
  assert.doesNotMatch(labels(optionsOf()[0]).join(" "),/設定售票開始提醒/);
  assert.equal(labels(optionsOf()[1]).at(-1),"設定活動開始提醒");
  safeNow+=1000; safeElapsed+=1000;
  await safeApp.observe([{...item,detail_evidence:[],scraped_at:new Date(safeNow).toISOString()}],price,source,readProof(2));
  assert.deepEqual(labels(optionsOf()[0]),["售票開始提醒","尚無可核對的售票開始時刻，不可設定。"]);
  assert.equal(labels(optionsOf()[1]).at(-1),"設定活動開始提醒");
  console.log("PASS V3_G05_DISTINCT_SALE_AND_ACTIVITY_CONTROLS");
  console.log("PASS V3_G05_EXACT_FOREGROUND_LOCAL_REMINDER_LIFECYCLE");
}


// Run the actual worker script and page bootstrap in separate modeled globals.
// Unlike a native Android cold reopen, neither CacheStorage nor IDB here is
// provided by a mobile browser.
async function testOfflineColdShell(html,js) {
  const base="https://fixture.invalid/eventradar/";
  const index=base+"index.html";
  const app=base+"pwa-freshness.js";
  const legacyWorkerURL=app+"?v3_offline_worker=ER-V3-G04-22";
  const version=js.match(/const version = "(ER-V3-G04-\d+)";/)[1];
  const workerURL=app+"?v3_offline_worker="+version;
  const exactPin=js.match(/const jsSha = "([0-9a-f]{64})";/)[1];
  const {webcrypto,createHash}=require("node:crypto");
  const key=base+"__eventradar_v3_offline_pair__/"+version;
  const name="eventradar-v3-shell:/eventradar/:"+version;
  const held= new Map([["other-app-cache\0asset","untouched"]]);
  const calls=[];
  let network="online", failInstall=false, truncated=false, oversize=false, rejectPut=false, savedBytes, puts=0;
  let scriptSource=js;
  const caches={
    async open(cacheName) {
      assert.equal(cacheName,name);
      return {put:async (url,response)=>{
        assert.equal(url,key);
        if (rejectPut) throw new Error("quota");
        const body=await response.text();
        held.set(cacheName+"\0"+url,body);
        savedBytes=body;puts++;
      }};
    },
    async match(url,options) {
      assert.equal(options.cacheName,name);
      assert.equal(url,key);
      const v=held.get(options.cacheName+"\0"+url);
      return v===undefined?undefined:new Response(v);
    }
  };
  class ServiceWorkerGlobalScope {}
  function bootWorker(code) {
    const hooks=new Map();
    const self=Object.assign(new ServiceWorkerGlobalScope(),{
      location:{href:workerURL},registration:{scope:base},caches,
      addEventListener(type,fn) {hooks.set(type,fn);},
      async fetch(request,options) {
        if (typeof request==="object") {
          assert.equal(options.cache,"no-store");
          calls.push(request.url);
          if (network==="offline") throw new Error("connection closed");
          const status=({deny:403,unauthorized:401,limited:429,gone:404,otherServer:502,
            maintenance:503,redirectedMaintenance:503,otherOriginMaintenance:503})[network]??200;
          const response=new Response("live navigation",{status});
          Object.defineProperties(response,{url:{value:network==="otherOriginMaintenance"
            ?"https://another.invalid/error":network==="redirectedMaintenance"?base+"maintenance":request.url},
            redirected:{value:network==="redirectedMaintenance"}});
          return response;
        }
        calls.push(request);
        assert.equal(options.redirect,"error");
        assert.equal(options.cache,"no-store");
        assert.ok(options.signal);
        assert.ok(request===index||request===app);
        const markerOnly='<!doctype html><html><head><meta name="eventradar-offline-shell" content="'+version+
          '"><link rel="manifest" href="manifest.json"></head><body><script src="pwa-freshness.js" defer></script></body></html>';
        const body=request===index?(truncated?markerOnly:html):(failInstall?scriptSource.replace(version,"bad"):
          oversize?"x".repeat(513*1024):scriptSource);
        const res=new Response(body,{headers:{"Content-Type":request===index?"text/html; charset=utf-8":"application/javascript"}});
        Object.defineProperty(res,"url",{value:request});
        return res;
      }
    });
    vm.runInNewContext(code,{self,ServiceWorkerGlobalScope,URL,Response,AbortController,
                             TextDecoder,TextEncoder,setTimeout,clearTimeout,crypto:webcrypto},
                       {filename:"eventradar-service-worker.js"});
    return hooks;
  }
  const events=bootWorker(js);
  function install(hooks=events) {
    let queued;
    hooks.get("install")({waitUntil(promise){queued=promise;}});
    return queued;
  }
  function fetchThrough(request) {
    let delivered;
    events.get("fetch")({request,respondWith(promise){delivered=promise;}});
    return delivered;
  }
  const nav=url=>({url,method:"GET",mode:"navigate"});
  const script=url=>({url,method:"GET",mode:"same-origin",destination:"script"});
  await install();
  assert.deepEqual(calls,[index,app],"install downloads only same-directory HTML and JS");
  const original=savedBytes;
  assert.equal(puts,1,"the two assets commit in a single cache entry");
  failInstall=true;
  await assert.rejects(install(),/OFFLINE_SHELL_ASSET_INTEGRITY_HOLD/);
  failInstall=false;truncated=true;
  await assert.rejects(install(),/OFFLINE_SHELL_ASSET_INTEGRITY_HOLD/);
  assert.equal(savedBytes,original,"marker-preserving incomplete 200 must retain the old shell");
  truncated=false;oversize=true;
  await assert.rejects(install(),/OFFLINE_SHELL_BODY_LIMIT/);
  oversize=false;
  await install();
  assert.equal(puts,1,"verified byte-equal version is reused without rewriting");
  held.delete(name+"\0"+key);rejectPut=true;
  await assert.rejects(install(),/quota/);
  assert.equal(held.has(name+"\0"+key),false,"no pair published after initial write failure");
  rejectPut=false;held.set(name+"\0"+key,original);
  assert.equal(savedBytes,original,"validation and quota failure preserve the incumbent pair");
  assert.equal(puts,1);
  assert.equal(held.get("other-app-cache\0asset"),"untouched");
  assert.equal(events.has("push"),false);
  assert.equal(events.has("sync"),false);
  assert.equal((await fetchThrough(nav(index))).status,200);
  network="deny";
  assert.equal((await fetchThrough(nav(index))).status,403,"do not mask access denial");
  for (const [scenario,status] of [["unauthorized",401],["limited",429],["gone",404],["otherServer",502],
      ["redirectedMaintenance",503],["otherOriginMaintenance",503]]) {
    network=scenario;
    assert.equal((await fetchThrough(nav(index))).status,status,"do not mask "+scenario);
  }
  network="maintenance";
  for (const url of [index,base]) {
    const before=calls.length;
    const fromLocal=await fetchThrough(nav(url));
    assert.equal(fromLocal.status,200,"exact-scope transient 503 can reopen a pinned shell");
    assert.match(await fromLocal.text(),/<meta name="eventradar-offline-state" content="cached">/);
    assert.deepEqual(calls.slice(before),[url],"maintenance never retries navigation");
  }
  held.delete(name+"\0"+key);
  assert.equal((await fetchThrough(nav(index))).status,503,"without a pinned shell preserve the origin 503");
  held.set(name+"\0"+key,JSON.stringify({...JSON.parse(original),version:"ER-V3-G04-0"}));
  assert.equal((await fetchThrough(nav(index))).status,503,"wrong-version shell cannot mask 503");
  held.set(name+"\0"+key,original);
  assert.equal(puts,1,"maintenance navigation does not write a cache entry");
  network="offline";
  const cached=await fetchThrough(nav(base));
  assert.equal(cached.headers.get("Content-Type"),"text/html; charset=UTF-8");
  const fallback=await cached.text();
  assert.match(fallback,/<meta name="eventradar-offline-state" content="cached">/);
  assert.doesNotMatch(fallback,/rel="manifest"/);
  const deferred=app+"?v3_offline_shell="+version+"."+exactPin;
  assert.ok(fallback.includes('src="pwa-freshness.js?v3_offline_shell='+version+'.'+exactPin+'"'));
  assert.match(cached.headers.get("Content-Security-Policy"),/connect-src 'none'/);

  // Independent replacement attempt after cached navigation: new Worker B
  // can validate its own changed bytes, but it cannot overwrite A's slot.
  const blank='const jsSha = "'+'0'.repeat(64)+'";';
  const differentNormalized=js.replace('const jsSha = "'+exactPin+'";',blank)+'\n// same-version candidate B';
  const pinB=createHash("sha256").update(differentNormalized).digest("hex");
  const variant=differentNormalized.replace(blank,'const jsSha = "'+pinB+'";');
  scriptSource=variant;
  await assert.rejects(install(bootWorker(variant)),/OFFLINE_SHELL_IMMUTABLE_VERSION_HOLD/);
  assert.equal(held.get(name+"\0"+key),original);
  scriptSource=js;
  network="online"; // Reconnect before the deferred script: still use its pair.
  const countBefore=calls.length;
  assert.equal(await (await fetchThrough(script(deferred))).text(),js);
  for (const extra of [base+"data.json",base+"platform_status.json",base+"manifest.json",
                      base+"icons/pwa.png",app,base+"?q=1","https://fixture.invalid/pokemon/"])
    assert.equal(fetchThrough(nav(extra)),undefined);
  assert.equal(fetchThrough(script(app)),undefined);
  assert.equal(fetchThrough({...nav(index),method:"POST"}),undefined);
  assert.equal(calls.length,countBefore);
  assert.equal(fetchThrough(script(app+"?v3_offline_shell="+version)),undefined);
  assert.equal(fetchThrough(script(app+"?v3_offline_shell="+version+"."+pinB)),undefined);
  const corrupted=JSON.parse(original);
  corrupted.js+="\n// unpinned";
  held.set(name+"\0"+key,JSON.stringify(corrupted));
  assert.equal((await fetchThrough(script(deferred))).type,"error","corrupt cache cannot change the executing script");
  held.delete(name+"\0"+key);
  network="offline";
  assert.equal((await fetchThrough(nav(index))).type,"error","missing shell never invents data");
  held.set(name+"\0"+key,original);

  const {openDB,getLocal,commitVersion,savePersonal,projectFormalRows}=
    require("../../docs/pwa-freshness.js").v3Local;
  const factory=testFactory(), db=await openDB(factory);
  const incoming=projectFormalRows([{platform:"fixture",source_event_id:"offline-1",title:"離線樣本",
    location:"臺北市",date:"2026-12-14",type:"展覽",scraped_at:"2026-12-13T00:00:00Z"}],()=> "");
  await commitVersion(db,{...incoming,version:"cached-fixture"},null,10);
  await savePersonal(db,{type:"prefs",values:{regions:["臺北市"],types:["展覽"],notices:true}});
  await savePersonal(db,{type:"mark",bucket:"favorites",id:incoming.rows[0].id,enabled:true});
  const ui=browserContext(makeClock(),()=>assert.fail("offline boot must never fetch formal data"));
  const {document}=ui.context;
  document.currentScript={src:deferred};
  document.querySelector=()=>({content:"cached"});
  ui.context.indexedDB=factory;
  ui.context.crypto=require("node:crypto").webcrypto;
  let activated;
  document.getElementById("v3-local-open").click=()=>{
    activated=ui.context.EventRadarV3Local.activate(null,()=> "");
  };
  vm.runInContext(fallback.match(/<script>([\s\S]*?)<\/script>/)[1],ui.context);
  vm.runInContext(await (await fetchThrough(script(deferred))).text(),ui.context);
  await activated;
  await ui.context.init();
  await ui.context.EventRadarReadOnlyFreshness.refresh();
  await ui.context.EventRadarReadOnlyFreshness.refreshPublishedCards();
  assert.equal(ui.nodes.get("v3-offline-banner").hidden,false);
  assert.match(ui.nodes.get("v3-local-count").textContent,/符合 1 筆/);
  const state=await getLocal(db);
  assert.equal(state.catalog.version,"cached-fixture");
  assert.equal(state.persona.favorites[incoming.rows[0].id],true);
  assert.deepEqual(state.persona.prefs.regions,["臺北市"]);

  const optin=browserContext(makeClock(),()=>assert.fail("shell opt-in must not fetch from window"));
  const online=optin.context, doc=online.document;
  doc.currentScript={src:app};
  online.location={href:index};
  online.isSecureContext=true;
  let clicked, registrations=0, cacheReads=0, foreignURL=null, activation="current", reg;
  online.caches={async match(...args) {
    cacheReads++;
    const record=await caches.match(...args);
    if (activation==="changed-during-cache-read") reg.waiting={scriptURL:workerURL,state:"installed"};
    return record;
  }};
  doc.getElementById("v3-offline-enable").addEventListener=(type,fn)=>{
    assert.equal(type,"click");clicked=fn;
  };
  online.navigator={serviceWorker:{
    async getRegistration(){
      if (foreignURL) return {scope:base,active:{scriptURL:foreignURL,state:"activated"}};
      if (activation==="waiting") return {scope:base,active:{scriptURL:legacyWorkerURL,state:"activated"}};
      return undefined;
    },
    async register(url,options){
      registrations++;
      assert.equal(url,workerURL);assert.equal(options.scope,base);
      reg=activation==="waiting" ? {scope:base,active:{scriptURL:legacyWorkerURL,state:"activated"},
        waiting:{scriptURL:url,state:"installed"}} : {scope:base,active:{scriptURL:url,state:"activated"}};
      return reg;
    }
  }};
  optin.context.TextDecoder=TextDecoder;
  optin.context.TextEncoder=TextEncoder;
  optin.context.crypto=webcrypto;
  vm.runInContext(js,online);
  assert.equal(registrations,0,"must not register automatically");
  await clicked();
  assert.equal(registrations,0,"must have a saved snapshot");
  online.EventRadarV3Local.hasSnapshot=()=>true;
  for (const url of [base+"other-worker.js",legacyWorkerURL+"&other=1",app+"?v3_offline_worker=ER-V3-G04-999"]) {
    foreignURL=url;
    await clicked();
    assert.equal(registrations,0,"must not replace a foreign or unknown later worker");
  }
  foreignURL=null;
  // The new release's valid shell is already staged, but the actual active
  // controller is the legacy worker. This must not become ready.
  activation="waiting";
  assert.equal(held.get(name+"\0"+key),original);
  await clicked();
  assert.equal(registrations,1,"allow the single exact legacy project URL to upgrade");
  assert.equal(cacheReads,0,"staged cache does not certify a waiting worker");
  assert.match(optin.nodes.get("v3-offline-status").textContent,/尚未啟用/);
  activation="changed-during-cache-read";
  await clicked();
  assert.match(optin.nodes.get("v3-offline-status").textContent,/尚未啟用/);
  activation="current";
  await clicked();
  assert.equal(registrations,3);
  assert.match(optin.nodes.get("v3-offline-status").textContent,/已準備離線開啟/);
  held.delete(name+"\0"+key);
  await clicked();
  assert.match(optin.nodes.get("v3-offline-status").textContent,/尚未就緒/);
  // The paired v32 update must accept only the exact previous v31 worker URL.
  const previousWorkerURL=app+"?v3_offline_worker=ER-V3-G04-31";
  const beforePrevious=registrations;
  foreignURL=previousWorkerURL+"&other=1";
  await clicked();
  assert.equal(registrations,beforePrevious,"modified v31 worker URL remains foreign");
  foreignURL=previousWorkerURL;
  await clicked();
  assert.equal(registrations,beforePrevious+1,"exact previous v31 worker can be upgraded");
  const exactV32=app+"?v3_offline_worker=ER-V3-G04-32";
  const beforeV32=registrations;
  foreignURL=exactV32+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV32,"modified v32 worker remains foreign");
  foreignURL=exactV32;
  await clicked();
  assert.equal(registrations,beforeV32+1,"exact previous v32 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V32_WORKER_EXACT_UPGRADE");
  const exactV33=app+"?v3_offline_worker=ER-V3-G04-33";
  const beforeV33=registrations;
  foreignURL=exactV33+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV33,"modified v33 worker remains foreign");
  foreignURL=exactV33;
  await clicked();
  assert.equal(registrations,beforeV33+1,"exact previous v33 worker can be upgraded");
  console.log("PASS R07_PREVIOUS_V33_WORKER_EXACT_UPGRADE");
  const exactV34=app+"?v3_offline_worker=ER-V3-G04-34";
  const beforeV34=registrations;
  foreignURL=exactV34+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV34,"modified v34 worker remains foreign");
  foreignURL=exactV34;
  await clicked();
  assert.equal(registrations,beforeV34+1,"exact previous v34 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V34_WORKER_EXACT_UPGRADE");
  const exactV35=app+"?v3_offline_worker=ER-V3-G04-35";
  const beforeV35=registrations;
  foreignURL=exactV35+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV35,"modified v35 worker remains foreign");
  foreignURL=exactV35;
  await clicked();
  assert.equal(registrations,beforeV35+1,"exact previous v35 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V35_WORKER_EXACT_UPGRADE");
  const exactV36=app+"?v3_offline_worker=ER-V3-G04-36";
  const beforeV36=registrations;
  foreignURL=exactV36+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV36,"modified v36 worker remains foreign");
  foreignURL=exactV36;
  await clicked();
  assert.equal(registrations,beforeV36+1,"exact previous v36 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V36_WORKER_EXACT_UPGRADE");
  const exactV37=app+"?v3_offline_worker=ER-V3-G04-37";
  const beforeV37=registrations;
  foreignURL=exactV37+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV37,"modified v37 worker remains foreign");
  foreignURL=exactV37;
  await clicked();
  assert.equal(registrations,beforeV37+1,"exact previous v37 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V37_WORKER_EXACT_UPGRADE");
  const exactV38=app+"?v3_offline_worker=ER-V3-G04-38";
  const beforeV38=registrations;
  foreignURL=exactV38+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV38,"modified v38 worker remains foreign");
  foreignURL=exactV38;
  await clicked();
  assert.equal(registrations,beforeV38+1,"exact previous v38 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V38_WORKER_EXACT_UPGRADE");
  const exactV39=app+"?v3_offline_worker=ER-V3-G04-39";
  const beforeV39=registrations;
  foreignURL=exactV39+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV39,"modified v39 worker remains foreign");
  foreignURL=exactV39;
  await clicked();
  assert.equal(registrations,beforeV39+1,"exact previous v39 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V39_WORKER_EXACT_UPGRADE");
  const exactV40=app+"?v3_offline_worker=ER-V3-G04-40";
  const beforeV40=registrations;
  foreignURL=exactV40+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV40,"modified v40 worker remains foreign");
  foreignURL=exactV40;
  await clicked();
  assert.equal(registrations,beforeV40+1,"exact previous v40 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V40_WORKER_EXACT_UPGRADE");
  const exactV41=app+"?v3_offline_worker=ER-V3-G04-41";
  const beforeV41=registrations;
  foreignURL=exactV41+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV41,"modified v41 worker remains foreign");
  foreignURL=exactV41;
  await clicked();
  assert.equal(registrations,beforeV41+1,"exact previous v41 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V41_WORKER_EXACT_UPGRADE");
  const exactV42=app+"?v3_offline_worker=ER-V3-G04-42";
  const beforeV42=registrations;
  foreignURL=exactV42+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV42,"modified v42 worker remains foreign");
  foreignURL=exactV42;
  await clicked();
  assert.equal(registrations,beforeV42+1,"exact previous v42 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V42_WORKER_EXACT_UPGRADE");
  const exactV43=app+"?v3_offline_worker=ER-V3-G04-43";
  const beforeV43=registrations;
  foreignURL=exactV43+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV43,"modified v43 worker remains foreign");
  foreignURL=exactV43;
  await clicked();
  assert.equal(registrations,beforeV43+1,"exact previous v43 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V43_WORKER_EXACT_UPGRADE");
  const exactV44=app+"?v3_offline_worker=ER-V3-G04-44";
  const beforeV44=registrations;
  foreignURL=exactV44+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV44,"modified v44 worker remains foreign");
  foreignURL=exactV44;
  await clicked();
  assert.equal(registrations,beforeV44+1,"exact previous v44 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V44_WORKER_EXACT_UPGRADE");
  const exactV45=app+"?v3_offline_worker=ER-V3-G04-45";
  const beforeV45=registrations;
  foreignURL=exactV45+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV45,"modified v45 worker remains foreign");
  foreignURL=exactV45;
  await clicked();
  assert.equal(registrations,beforeV45+1,"exact previous v45 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V45_WORKER_EXACT_UPGRADE");
  const exactV46=app+"?v3_offline_worker=ER-V3-G04-46";
  const beforeV46=registrations;
  foreignURL=exactV46+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV46,"modified v46 worker remains foreign");
  foreignURL=exactV46;
  await clicked();
  assert.equal(registrations,beforeV46+1,"exact previous v46 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V46_WORKER_EXACT_UPGRADE");
  const exactV47=app+"?v3_offline_worker=ER-V3-G04-47";
  const beforeV47=registrations;
  foreignURL=exactV47+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV47,"modified v47 worker remains foreign");
  foreignURL=exactV47;
  await clicked();
  assert.equal(registrations,beforeV47+1,"exact previous v47 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V47_WORKER_EXACT_UPGRADE");
  const exactV48=app+"?v3_offline_worker=ER-V3-G04-48";
  const beforeV48=registrations;
  foreignURL=exactV48+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV48,"modified v48 worker remains foreign");
  foreignURL=exactV48;
  await clicked();
  assert.equal(registrations,beforeV48+1,"exact previous v48 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V48_WORKER_EXACT_UPGRADE");
  const exactV49=app+"?v3_offline_worker=ER-V3-G04-49";
  const beforeV49=registrations;
  foreignURL=exactV49+"&other=1";
  await clicked();
  assert.equal(registrations,beforeV49,"modified v49 worker remains foreign");
  foreignURL=exactV49;
  await clicked();
  assert.equal(registrations,beforeV49+1,"exact previous v49 worker can be upgraded");
  console.log("PASS R06_PREVIOUS_V49_WORKER_EXACT_UPGRADE");
  console.log("PASS V3_G04_OPT_IN_ATOMIC_SHELL_COLD_START_LKG_NODE_MODEL");
}


async function testCandidateDetailCallbackBinding(html) {
  const cut=(start,end)=>{const a=html.indexOf(start),b=html.indexOf(end,a+start.length);assert.ok(a>=0&&b>a);return html.slice(a,b);};
  const nodes=new Map(),createNode=()=>({hidden:false,style:{},textContent:'',value:'',children:[],listeners:{},
    classList:Object.assign(new Set(),{remove(name){this.delete(name);}}),
    replaceChildren(...children){this.children=children;},append(...children){this.children.push(...children);},
    removeAttribute(key){delete this[key];},addEventListener(type,fn){this.listeners[type]=fn;}});
  const node=id=>{if(!nodes.has(id))nodes.set(id,createNode());return nodes.get(id);};
  let suspended=0,formalRenders=0;
  const formalUrl='https://example.invalid/formal',formalRows=[{title:'Formal untouched',url:formalUrl}];
  const context=vm.createContext({URL,TextDecoder,window:{EventRadarV3Local:{suspend(){suspended++;}}},
    allEvents:formalRows,readEvents:[formalUrl],formalEventDetailEvidence(){return [];},
    document:{getElementById:node,querySelector:node,createElement:createNode},
    closeModal(){node('detail-modal').classList.remove('open');},
    renderList(){formalRenders++;},renderPagination(){}});
  vm.runInContext(cut('let candidateReviewActive = false;','    let allEvents = [];')+
    cut('function candidateReviewField(','    // UI budget for the entire same-origin read'),context);
  const select=async rows=>{const blob=new Blob([JSON.stringify(rows)]);await context.loadCandidateReview({target:{value:'fixture-local',files:[blob]}});};
  const record=(prefix,index)=>({title:prefix+' '+index,source_event_id:prefix+index,platform:'Fixture',
    url:'https://example.invalid/'+prefix+'/'+index,_candidate:{scope:'CANDIDATE_PREVIEW_ONLY',decision:'REVIEW',published:false,
      formal_field_pass:false,golden_accepted:false,hold_reasons:['fixture']}});
  const modal=()=>node('detail-modal').classList.has('open'),title=()=>node('m-title').textContent,link=()=>node('m-link').href;
  const click=i=>node('candidate-review-cards').children[i].listeners.click;
  const checks=[],check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const A=[record('A',0),record('A',1)],B=[record('B',0),record('B',1)],C=[record('C',0),record('C',1)];
  await select(A);const old=click(1);old();
  check('initial current card exact detail',()=>{assert.ok(modal());assert.equal(title(),A[1].title);assert.equal(link(),A[1].url);});
  await select(B);
  check('successful replacement closes old modal',()=>assert.equal(modal(),false));
  const beforeStale=[title(),link()]; old();
  check('stale callback cannot open detail in replacement file',()=>assert.equal(modal(),false));
  check('stale callback cannot overwrite title or link',()=>assert.deepEqual([title(),link()],beforeStale));
  const current=click(1);current();
  check('new callback opens exact replacement detail',()=>{assert.ok(modal());assert.equal(title(),B[1].title);assert.equal(link(),B[1].url);});
  context.closeModal();await select([]);
  check('rejected replacement keeps current cards',()=>assert.equal(node('candidate-review-cards').children.length,2));
  current();
  check('rejected replacement preserves current click authority',()=>{assert.ok(modal());assert.equal(title(),B[1].title);});
  context.closeModal();await context.loadCandidateReview({target:{value:'',files:[]}});
  current();
  check('cancel leaves current click usable',()=>assert.equal(title(),B[1].title));
  context.closeCandidateReview();current();
  check('closed candidate mode denies old callback',()=>assert.equal(modal(),false));
  await select(C);current();
  check('reopened mode cannot reuse old callback',()=>assert.equal(modal(),false));
  click(1)();
  check('reopened current callback selects exact C row',()=>{assert.equal(title(),C[1].title);assert.equal(link(),C[1].url);});
  context.openCandidateDetail(0);
  check('legacy direct current index still usable',()=>{assert.equal(title(),C[0].title);assert.equal(link(),C[0].url);});
  check('formal rows untouched',()=>assert.deepEqual(context.allEvents,formalRows));
  check('formal read receipts untouched',()=>assert.deepEqual(context.readEvents,[formalUrl]));
  check('successful imports only suspend 3 times',()=>assert.equal(suspended,3));
  check('only explicit close mode renders formal list',()=>assert.equal(formalRenders,1));
  for(const r of checks)console.log(JSON.stringify(r));
  const passed=checks.filter(r=>r.pass).length;
  console.log('R06_CANDIDATE_DETAIL_CALLBACK_BINDING '+passed+'/'+checks.length);
  if(passed!==checks.length)throw Error('R06_CANDIDATE_DETAIL_CALLBACK_BINDING failures');
}

async function testCandidateFileSelectionOrder(html) {
  const cut = (start, end) => {
    const a=html.indexOf(start), b=html.indexOf(end,a+start.length);
    assert.ok(a>=0 && b>a);
    return html.slice(a,b);
  };
  assert.match(html,/id="candidate-file-input"[^>]*onchange="loadCandidateReview\(event\)"/);
  assert.match(html,/id="candidate-review-search"[\s\S]*?oninput="updateCandidateReviewFilters\(\)"/);
  assert.match(html,/id="candidate-review-category" onchange="updateCandidateReviewFilters\(\)"/);
  const nodes = new Map();
  const createNode = () => ({
    hidden:false, style:{}, textContent:"", value:"", children:[], listeners:{},
    classList:Object.assign(new Set(),{remove(name){this.delete(name);}}),
    replaceChildren(...children){this.children=children;},
    append(...children){this.children.push(...children);},
    removeAttribute(key){delete this[key];},
    addEventListener(type,fn){this.listeners[type]=fn;}
  });
  const node=id=>{if(!nodes.has(id)) nodes.set(id,createNode()); return nodes.get(id);};
  let suspended=0, formalRenders=0;
  const formalUrl="https://example.invalid/formal-old";
  const context=vm.createContext({
    URL, TextDecoder, window:{EventRadarV3Local:{suspend(){suspended++;}}},
    allEvents:[{url:formalUrl,title:"正式清單原活動",platform:"fixture",type:"其他"}],
    readEvents:[formalUrl], formalEventDetailEvidence(){return [];},
    document:{getElementById:node,querySelector:node,createElement:createNode},
    closeModal(){for(const overlay of ["detail-modal","settings-modal"]) node(overlay).classList.remove("open");},
    renderList(){formalRenders++;},renderPagination(){}
  });
  vm.runInContext(cut("let candidateReviewActive = false;","    let allEvents = [];")+
    cut("function candidateReviewField(","    // UI budget for the entire same-origin read")+
    cut("function openDetail(","    function closeModal("),context);
  const msg=node("candidate-review-msg"), cards=node("candidate-review-cards");
  const json=(title,count=1)=>JSON.stringify(Array.from({length:count},(_,i)=>({
    title:title+(i?"："+i:""),platform:"fixture",url:"https://example.invalid/events/"+i,
    _candidate:{scope:"CANDIDATE_PREVIEW_ONLY",decision:"REVIEW",published:false,
      formal_field_pass:false,golden_accepted:false,hold_reasons:["fixture"]}
  })));
  const selectFile=(file)=>context.loadCandidateReview({target:{value:"frontend-local-file",files:[file]}});
  const select=(body,size=100)=>{
    const read=()=>Promise.resolve(body).then(value=>new Blob([value]));
    return selectFile({size,text:()=>read().then(blob=>blob.text()),
      arrayBuffer:()=>read().then(blob=>blob.arrayBuffer())});
  };
  const visibleCards=()=>cards.children.filter(card=>!card.hidden);
  const title=()=>visibleCards()[0]?.children.at(-1).children[1].textContent;
  node("candidate-review-list").hidden=true;
  await select("[]");
  assert.match(msg.textContent,/匯入拒絕：空清單未附可核對的零活動證據/);
  assert.match(msg.textContent,/尚未匯入有效候選/);
  assert.doesNotMatch(msg.textContent,/已載入|已保留/);
  assert.equal(node("candidate-review-list").hidden,true);
  assert.equal(node("#event-list").hidden,false);
  assert.equal(cards.children.length,0);
  assert.equal(suspended,0,"empty input cannot activate a first candidate preview");

  await select(JSON.stringify({events:[],status:"VERIFIED_ZERO"}));
  assert.match(msg.textContent,/匯入拒絕：必須是 1～500 筆活動的 JSON 陣列/);
  assert.equal(node("candidate-review-list").hidden,true,"an unrecognized envelope grants no authority");
  assert.equal(suspended,0);

  // Users can still open a formal event while their first local file is pending.
  const firstRejected=delayed();
  const pendingFailure=select(firstRejected.promise);
  context.openDetail(formalUrl);
  assert.equal(node("m-title").textContent,"正式清單原活動");
  assert.equal(node("detail-modal").classList.has("open"),true);
  node("settings-modal").classList.add("open");
  await context.loadCandidateReview({target:{value:"",files:[]}});
  assert.equal(node("detail-modal").classList.has("open"),true,"cancel is not a mode switch");
  firstRejected.resolve("{");
  await pendingFailure;
  assert.match(msg.textContent,/匯入拒絕/);
  assert.equal(node("detail-modal").classList.has("open"),true,"failed first import leaves formal details open");
  assert.equal(node("settings-modal").classList.has("open"),true);
  assert.equal(formalRenders,1,"actual formal detail rendered once");

  const changing=delayed();
  const first=select(changing.promise);
  await select(json("較新的選擇",2));
  assert.equal(node("detail-modal").classList.has("open"),false,"first successful import retires the open formal detail");
  assert.equal(node("settings-modal").classList.has("open"),true,"successful import leaves settings open");
  console.log("PASS CANDIDATE_FIRST_SUCCESS_RETIRE_FORMAL_DETAIL_ONLY");
  const newestMessage=msg.textContent;
  changing.resolve(json("較舊的選擇"));
  await first;
  assert.equal(title(),"較新的選擇","later completion cannot overwrite the latest selected candidate");
  assert.equal(msg.textContent,newestMessage);
  assert.equal(suspended,1,"a stale file cannot re-enter candidate mode");

  const lateMalformed=delayed();
  const previous=select(lateMalformed.promise);
  node("detail-modal").classList.add("open");
  node("settings-modal").classList.add("open");
  await select(json("下一份有效清單"));
  lateMalformed.resolve("{");
  await previous;
  assert.equal(title(),"下一份有效清單");
  assert.match(msg.textContent,/已載入 1 筆/,"obsolete errors cannot replace the active status");
  assert.equal(node("detail-modal").classList.has("open"),false,"replacement closes only the stale detail");
  assert.equal(node("settings-modal").classList.has("open"),true,"replacement leaves settings open");

  const olderValid=delayed();
  const heldRead=select(olderValid.promise);
  node("detail-modal").classList.add("open");
  await select('{"events":[]}');
  assert.equal(title(),"下一份有效清單","the latest wrong schema preserves the usable candidate");
  assert.match(msg.textContent,/匯入拒絕/);
  const rejectedMessage=msg.textContent;
  olderValid.resolve(json("不得以較早檔案替代目前有效清單"));
  await heldRead;
  assert.equal(title(),"下一份有效清單");
  assert.equal(msg.textContent,rejectedMessage);
  assert.equal(node("detail-modal").classList.has("open"),true,"rejected input leaves the current detail open");

  let rejectOldRead;
  const failedFile=new Promise((_,reject)=>{rejectOldRead=reject;});
  const oldRead=select(failedFile);
  await select(json("讀取失敗不影響新的有效清單"));
  rejectOldRead(new Error("fixture old read failure"));
  await oldRead;
  assert.match(msg.textContent,/已載入 1 筆/,"a superseded file read rejection is silent");
  assert.equal(title(),"讀取失敗不影響新的有效清單");

  const afterExit=delayed();
  const exiting=select(afterExit.promise);
  context.closeCandidateReview();
  afterExit.resolve(json("離開後才讀完"));
  await exiting;
  assert.equal(node("candidate-review-list").hidden,true);
  assert.equal(node("#event-list").hidden,false);
  assert.equal(msg.textContent,"");
  assert.equal(formalRenders,2,"leaving preview returns to the formal context once");

  const latestValid=delayed();
  const valid=select(latestValid.promise);
  await context.loadCandidateReview({target:{value:"",files:[]}});
  latestValid.resolve(json("取消選檔不影響正在讀取"));
  await valid;
  assert.equal(title(),"取消選檔不影響正在讀取");
  console.log("PASS CANDIDATE_LATEST_LOCAL_SELECTION_EXIT_AND_REJECTED_SCHEMA");

  // Use real Blob decoding: file.text() turns these invalid bytes into a
  // replacement character that still forms valid JSON and changes a title.
  const [left,right]=json("損壞活動@@RAW@@").split("@@RAW@@");
  const badFile=new Blob([left,Uint8Array.of(0xc3,0x28),right]);
  assert.match(JSON.parse(await badFile.text())[0].title,/�\(/);
  const keptCard=cards.children[0], keptTitle=title(), previousSuspended=suspended;
  node("detail-modal").classList.add("open");
  await selectFile(badFile);
  assert.match(msg.textContent,/匯入拒絕：候選檔案不是有效的 UTF-8/);
  assert.equal(cards.children[0],keptCard,"invalid bytes must not replace last good activity");
  assert.equal(title(),keptTitle);
  assert.equal(suspended,previousSuspended);
  assert.equal(node("detail-modal").classList.has("open"),true);
  const slowBytes=delayed();
  const stale=selectFile({size:badFile.size,text:()=>slowBytes.promise.then(()=>badFile.text()),
    arrayBuffer:()=>slowBytes.promise.then(()=>badFile.arrayBuffer())});
  await selectFile(new Blob([Uint8Array.of(0xef,0xbb,0xbf),json("有效中文 � 原字")]));
  assert.equal(title(),"有效中文 � 原字","BOM and genuinely encoded U+FFFD remain displayable");
  const successMessage=msg.textContent;
  slowBytes.resolve();
  await stale;
  assert.equal(title(),"有效中文 � 原字");
  assert.equal(msg.textContent,successMessage,"stale invalid bytes cannot disturb newer valid input");
  console.log("PASS CANDIDATE_FILE_STRICT_UTF8_REAL_BLOB");

  // Imported consumer fixture only; no publisher, exporter, transport or real evidence.
  const fixture=JSON.parse(json("測試活動",3));
  const bindField=(row,key,value,role)=>{
    row[key]=value;
    row._candidate.sources=[row.url];
    row._candidate.field_evidence ??= {};
    row._candidate.field_evidence[key]={
      source:row.url, observed_at:"2026-01-01T00:00:00Z", value, role, decision:"REVIEW"
    };
  };
  fixture[0].title="合成 ＳＴＡＧＥ A"; fixture[0].type="音樂";
  bindField(fixture[0],"date","2026-12-31","EVENT_DATE");
  bindField(fixture[0],"location","測試場地甲","EVENT_VENUE");
  fixture[1].title="合成市集"; fixture[1].type=" 市集 ";
  fixture[1].location="無收據的場地";
  fixture[2].title="合成 ＳＴＡＧＥ C"; fixture[2].type="音樂";
  bindField(fixture[2],"location","測試場地乙","EVENT_VENUE");
  await select(JSON.stringify(fixture));
  const query=node("candidate-review-search"), category=node("candidate-review-category");
  assert.deepEqual(Array.from(category.children,x=>x.value).sort(),["","市集","音樂"].sort());
  assert.match(node("candidate-review-count").textContent,/3／3/);
  const originalCards=cards.children.slice();
  query.value="stage 場地乙"; category.value="音樂";
  context.updateCandidateReviewFilters();
  assert.equal(visibleCards().length,1);
  assert.equal(title(),"合成 ＳＴＡＧＥ C");
  originalCards.forEach((card,i)=>assert.equal(cards.children[i],card,
    "filters only change visibility, never recreate image nodes"));
  visibleCards()[0].listeners.click();
  assert.equal(node("m-title").textContent,"合成 ＳＴＡＧＥ C","detail keeps the canonical row index");
  assert.equal(node("m-location").textContent,"測試場地乙");
  assert.equal(node("m-price").textContent,"未確認","no assumed ticket price");
  assert.equal(node("m-date").textContent,"未確認","no assumed date");
  node("settings-modal").classList.add("open");
  query.value="無收據的場地"; category.value="";
  context.updateCandidateReviewFilters();
  assert.equal(visibleCards().length,0,"an unproven venue is not searchable");
  assert.match(node("candidate-review-count").textContent,/未變更原清單/);
  assert.equal(node("detail-modal").classList.has("open"),false);
  assert.equal(node("settings-modal").classList.has("open"),true);
  query.value="2026-12-31"; category.value="音樂";
  context.updateCandidateReviewFilters();
  assert.equal(title(),"合成 ＳＴＡＧＥ A");
  assert.equal(visibleCards().length,1);
  const retained=visibleCards()[0];
  const oldCount=node("candidate-review-count").textContent;
  const oldSuspend=suspended;
  await select('[]');
  assert.match(msg.textContent,/匯入拒絕：空清單未附可核對的零活動證據/);
  assert.match(msg.textContent,/已保留上一份有效候選/);
  assert.doesNotMatch(msg.textContent,/已載入|尚未匯入/);
  assert.equal(node("candidate-review-count").textContent,oldCount);
  assert.equal(suspended,oldSuspend,"rejected import does not activate another preview");
  assert.equal(visibleCards()[0],retained,"bare unproven empty array cannot replace candidate LKG");
  await select('[]',2*1024*1024+1);
  assert.match(msg.textContent,/候選檔案超過 2 MB/);
  assert.equal(visibleCards()[0],retained);
  await select('{"events":[],"status":"VERIFIED_ZERO"}');
  assert.match(msg.textContent,/匯入拒絕：必須是 1～500 筆活動的 JSON 陣列/);
  assert.equal(visibleCards()[0],retained);
  await select('{');
  assert.match(msg.textContent,/匯入拒絕/);
  assert.doesNotMatch(msg.textContent,/未附可核對的零活動證據/);
  assert.equal(visibleCards()[0],retained);
  assert.equal(query.value,"2026-12-31");
  assert.equal(category.value,"音樂");
  assert.equal(formalRenders,2,"candidate selection and filtering do not render or mutate formal feed");
  context.closeCandidateReview();
  assert.equal(query.value,"");
  assert.equal(category.value,"");
  assert.equal(cards.children.length,0,"closed preview releases the prior card subtree");
  assert.equal(node("#event-list").hidden,false);
  assert.equal(formalRenders,3,"closing this candidate preview makes one more formal render");
  console.log("PASS CANDIDATE_SEARCH_CATEGORY_PROVENANCE_DETAILS_AND_LKG");

  // Exercise the actual file import, card and detail with synthetic REVIEW receipts.
  const unknown="票價詳官方資訊", exact="NT$1,200 起（詳官方）";
  const labelled="一般票：NT$1,200", other="https://example.invalid/other";
  const prices=[
    ["一般票：限量 300 張，每張 NT$1,200",exact],
    ["一般票：1,200～1,500 元",exact],
    ["標準票: 1200 ~ 1500元",exact],
    ["一般入場票 1,500 至 1,200 元",exact],
    ["一般票：限量 300 張，每張 1,200～1,500 元",exact],
    ["一般票 1,200 元～1,500 元",exact],
    ["一般票 1,500／1,200／1,800 元",exact],
    ["一般票 1,200、1,500 元；VIP 套票 NT$300",exact],
    ["一般票 100－999,999元","NT$100 起（詳官方）"],
    ...["〜","-","–","—","－"].map(sep=>["一般票 1,200"+sep+"1,500 元",exact]),
    ...["一般票 1,200～1,500","一般票 300 張～1,500 元","一般票 限量 300 張／1,200 元",
      "一般票 1,200～1,500 張","一般票 1,200～1,500 元／300 張","一般票 300／NT$1,200 元",
      "一般票 2026-12-19 元","一般票 2026/12/19～1,500 元","一般票 1,200～1,500 元（限量 300 張）",
      "一般票 1,200～～1,500 元","一般票 ～1,500 元","一般票 1,200～ 元","一般票 1,200～1,500～1,800 元",
      "一般票 1,200／1,500～1,800 元","一般票 1,200～1,500 元元","一般票 1,200～1,500.50 元",
      "一般票 1,20～1,500 元","一般票 1,200～1,50 元","一般票 1,200～01,500 元",
      "一般票 0～1,500 元","一般票 1,200～1,000,000 元","一般票 1,200～1,500 元 折扣 300 元",
      "一般票 1,200～1,500 元 服務費 300 元","一般票 1,200～VIP 1,500 元"].map(value=>[value,unknown]),
    [labelled,exact],
    ["標準票: 每張 1200 元",exact],
    ["一般入場票 NT$2,880／3,380／3,880／4,880；VIP 套票 NT$5,880（另加收每張 NT$200 手續費）","NT$2,880 起（詳官方）"],
    ["一般票 NT$2,000～NT$1,200",exact],
    ["預售單日 NT$150／原價 NT$250；預售雙日 NT$250／原價 NT$500","單日預售 NT$150 起（依預售條件）"],
    ["預售單日 NT$1,200", "單日預售 NT$1,200 起（依預售條件）"],
    ["預售單日 NT$99 元 / 原價：NT$150 元", "單日預售 NT$99 起（依預售條件）"],
    ["預售單日 NT$999,999", "單日預售 NT$999,999 起（依預售條件）"],
    ...["預售單日 NT$1,20","預售單日 NT$1,200.50","預售單日 NT$1,200 張",
      "預售單日 NT$1,200／原價 NT$2,00","預售單日 NT$150／原價 NT$250.50",
      "預售單日 NT$150/2026/12/25","預售單日 NT$150 起 VIP","預售單日 NT$150／手續費 NT$250",
      "預售單日 NT$0","預售單日 NT$1,000,000"].map(value=>[value,unknown]),
    ["一般票 NT$100","NT$100 起（詳官方）"],
    ["一般票 NT$999,999","NT$999,999 起（詳官方）"],
    ...["未確認","UNKNOWN","一般票：限量 300 張","一般票：300","一般票：2026 年第 123 場",
      "一般票：限量 300 張，每張待公告","一般票 第 300 區 NT$1,200","一般票：NT$1,200／300 張",
      "一般票 NT$1,20","一般票 NT$1,200.50","一般票 NT$0","一般票 NT$1,000,000",
      "一般票 NT$1,200／1,000,000","一般票 VIP 套票 NT$300","一般票 NT$1,200 加收 NT$300 手續費",
      "一般票 服務費 NT$300","一般票 NT$1,200（會員折扣）"].map(value=>[value,unknown]),
    [labelled,unknown,{role:"SERVICE_FEE"}],
    [labelled,unknown,{role:"VIP_ADDON_PRICE"}],
    [labelled,unknown,{source:other}],
    [labelled,unknown,{decision:"UNKNOWN"}],
    [labelled,unknown,{value:"一般票 NT$300"}],
    [labelled,unknown,{observed_at:"2026-01-01T00:00:00"}],
    [labelled,unknown,null]
  ];
  const tickets=JSON.parse(json("合成票價驗證",prices.length));
  tickets.forEach((row,i)=>{
    const [price,,change]=prices[i];
    bindField(row,"price",price,"EVENT_ADMISSION_PRICE");
    if (change===null) delete row._candidate.field_evidence.price;
    else if (change) {
      row._candidate.sources.push(other); // even a listed source cannot prove another event
      Object.assign(row._candidate.field_evidence.price,change);
    }
  });
  await select(JSON.stringify(tickets));
  const ticketCards=visibleCards();
  assert.equal(ticketCards.length,prices.length);
  ticketCards.forEach((card,i)=>{
    const [price,expected,change]=prices[i];
    card.listeners.click();
    assert.equal(node("m-title").textContent,tickets[i].title);
    assert.equal(node("m-price").textContent,change===undefined?price:"未確認");
    if (change!==undefined) assert.match(node("m-desc").textContent,/FIELD_PRICE_PROVENANCE_HOLD/);
    assert.equal(card.children.at(-1).children[3].textContent,expected,price);
  });
  context.closeCandidateReview();
  console.log("PASS CANDIDATE_ADMISSION_PRICE_TOKENS_AND_PROVENANCE",prices.length);
}

// Owner-adopted eight bounded 08:00 offline regressions; existing suite preserved.
async function testAdopted0800CumulativeRepairs(html, js) {
  await (async function(inputSource) {
    "use strict";
    // Focused R07 offline import/search regression. Run: node focused_geographic_location_alias.test.js /path/to/index.html
    // Uses original source fragments and synthetic local files only. No network, no formal catalog.
    const fs=require("node:fs"), vm=require("node:vm");
    const html=inputSource;
    const cut=(start,end)=>{const a=html.indexOf(start),b=html.indexOf(end,a+start.length);
      if(a<0||b<a) throw Error("SOURCE_ANCHOR_MISSING");return html.slice(a,b);};
    const nodes=new Map(), createNode=()=>({
      hidden:false,style:{},textContent:"",value:"",children:[],listeners:{},
      classList:Object.assign(new Set(),{remove(name){this.delete(name);}}),
      replaceChildren(...children){this.children=children;},append(...children){this.children.push(...children);},
      removeAttribute(key){delete this[key];},addEventListener(type,fn){this.listeners[type]=fn;}});
    const node=id=>{if(!nodes.has(id))nodes.set(id,createNode());return nodes.get(id);};
    const context=vm.createContext({
      URL,TextDecoder,window:{EventRadarV3Local:{suspend(){}}},
      document:{getElementById:node,querySelector:node,createElement:createNode},closeModal(){},
      renderList(){},renderPagination(){}
    });
    vm.runInContext(cut("let candidateReviewActive = false;","    let allEvents = [];")+
      cut("function candidateReviewField(","    // UI budget for the entire same-origin read"),context);
    const geoFacts=[{"title":"臺灣合成 ＳＴＡＧＥ A","platform":"fixtures","type":"音樂","date":"2027-01-01","location":"臺北市合成場地"},{"title":"合成市集","platform":"fixtures","type":"市集","date":"未確認","location":"台北市合成場地"},{"title":"臺中合成 ＳＴＡＧＥ B","platform":"fixtures","type":"音樂","date":"2027-01-02","location":"台中市合成場地"},{"title":"其他活動","platform":"fixtures","type":"音樂","date":"未確認","location":"未確認"},{"title":"唱片舞台","platform":"fixtures","type":"演出","date":"2027-01-03","location":"新北市"},{"title":"南部合成活動","platform":"fixtures","type":"演出","date":"2027-01-04","location":"臺南市"},{"title":"東部合成活動","platform":"fixtures","type":"演出","date":"2027-01-05","location":"台東縣"},{"title":"舞台中央劇場","platform":"跨平台中的資料","type":"演出","date":"2027-01-06","location":"舞台中央劇場"},{"title":"合成戶外活動","platform":"fixtures","type":"演出","date":"2027-01-07","location":"合成地（臺灣）"}];
    const geo=geoFacts.map((r,i)=>{
      const url="https://example.invalid/events/"+i;
      const meta={scope:"CANDIDATE_PREVIEW_ONLY",decision:"REVIEW",
        published:false,formal_field_pass:false,golden_accepted:false,hold_reasons:["synthetic"]};
      const location=r.location==="未確認"?"台北市未經確認":r.location;
      if (r.location!=="未確認") {
        meta.sources=[url];meta.field_evidence={location:{source:url,observed_at:"2026-01-01T00:00:00Z",
          value:location,role:"EVENT_VENUE",decision:"REVIEW"}};
      }
      return {title:r.title,type:r.type,platform:r.platform,url,location,_candidate:meta};
    });
    async function main() {
      const body=new Blob([JSON.stringify(geo)]);
      await context.loadCandidateReview({target:{value:"synthetic",files:[body]}});
      const cards=node("candidate-review-cards"),cardNodes=cards.children.slice();
      if(cardNodes.length!==geo.length) throw Error("FIXTURE_INGEST_FAILED: "+node("candidate-review-msg").textContent);
      let pass=0,fail=0;
      for(const [label,term,kind,expected] of [["A 台北 alias","台北","",[0,1]],["B 臺北 alias","臺北","",[0,1]],["C multi-term category","stage 台北","音樂",[0]],["D exact locality with suffix","臺中市","音樂",[2]],["E Taiwan location token alias","台灣","",[8]],["F southern venue alias","台南","演出",[5]],["G eastern venue alias","臺東","演出",[6]],["H NFKC fullwidth existing","stage B","音樂",[2]],["I unconfirmed venue not searchable","未確認","",[]],["J category excludes otherwise match","臺中","市集",[]],["K unrelated character not broadened","舞臺","",[]],["L canonical original exact preserved","舞台","演出",[4,7]],["M avoid alias across title or platform","臺中","",[2]],["N preserve raw single 台","台","",[1,2,4,6,7]],["O preserve raw single 臺","臺","",[0,2,5,8]],["P explicit suffix both variants","台北市","",[0,1]],["Q unrecognized query not expanded","台灣合成","",[]],["R original title query remains","臺灣合成","",[0]]]) {
        node("candidate-review-search").value=term; node("candidate-review-category").value=kind;
        context.updateCandidateReviewFilters();
        const actual=cards.children.flatMap((x,i)=>x.hidden?[]:[i]);
        const ok=JSON.stringify(actual)===JSON.stringify(expected)&&cardNodes.every((x,i)=>x===cards.children[i]);
        console.log(JSON.stringify({label,pass:ok,term,kind,expected,actual}));
        ok?pass++:fail++;
      }
      cardNodes[0].listeners.click();
      const provenance=node("m-title").textContent==="臺灣合成 ＳＴＡＧＥ A"&&node("m-location").textContent==="臺北市合成場地";
      console.log(JSON.stringify({label:"S canonical display retains spelling",pass:provenance}));
      provenance?pass++:fail++;
      console.log(JSON.stringify({pass,fail,scope:"SYNTHETIC_LOCAL_FILE_IMPORT_AND_SEARCH_ONLY"}));
      if(fail)throw new Error("ADOPTED_0800_location_alias_FAILED");
    }
    await main();
    
  })(html);
  await (async function(inputSource) {
    "use strict";
    const fs=require("node:fs"), assert=require("node:assert/strict");
    const s=inputSource;
    const a=s.indexOf("function dateKey("),b=s.indexOf("\n// Reminder timestamps",a);
    if(a<0||b<a)throw Error("exact source anchor missing");
    const dateKey=new Function(s.slice(a,b)+"\nreturn dateKey;")();
    const cases=[["2027-01-02T10:30:09+08:00",1798857009000],["2027-01-02T10:30:59+08:00",1798857059000],["2027-01-02T10:30:60+08:00",null],["2027-01-02T10:30:99+08:00",null],["2027-01-02",1798819200000],["2027-01-02 10:30:01",1798857001000],["2027-01-02T10:30Z",1798885800000],["2027-02-30T10:30:01+08:00",null],["2027-01-02T24:00:01+08:00",null],["2027-01-02T10:30:00-05:00",1798903800000],["2027-01-02T10:30",1798857000000],["2027-01-02T10:30:03Z",1798885803000]];
    let pass=0,fail=0;
    for(const [value,expected] of cases){const actual=dateKey(value);const ok=actual===expected;console.log(JSON.stringify({value,expected,actual,pass:ok}));ok?pass++:fail++;}
    console.log(JSON.stringify({pass,fail,scope:"synthetic date sort key only; no reminder/real data"}));if(fail)throw new Error("ADOPTED_0800_datekey_seconds_FAILED");
    
  })(js);
  await (async function(inputSource) {
    "use strict";
    const fs=require("node:fs");
    const s=inputSource;
    const a=s.indexOf("const REGIONS"),b=s.indexOf("function favoriteLabel(",a);
    if(a<0||b<a)throw Error("SOURCE_ANCHOR_MISSING");
    const {normalizeCatalog,previewRows}=new Function(s.slice(a,b)+"\nreturn {normalizeCatalog,previewRows}")();
    const fixture=[{"region":"","location":"臺北市場館、臺中市場館","expected":"未標示","source_event_id":"0","platform":"synthetic","title":"example 0","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"台北市/台中市","expected":"未標示","source_event_id":"1","platform":"synthetic","title":"example 1","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"高雄市、臺南市","expected":"未標示","source_event_id":"2","platform":"synthetic","title":"example 2","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"臺北市 A 臺北市 B","expected":"臺北市","source_event_id":"3","platform":"synthetic","title":"example 3","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"台北市 A","expected":"臺北市","source_event_id":"4","platform":"synthetic","title":"example 4","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"臺中市","location":"臺北市、臺中市","expected":"臺中市","source_event_id":"5","platform":"synthetic","title":"example 5","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"台北市","location":"新北市","expected":"臺北市","source_event_id":"6","platform":"synthetic","title":"example 6","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"線上","expected":"未標示","source_event_id":"7","platform":"synthetic","title":"example 7","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"未知","location":"臺東縣","expected":"臺東縣","source_event_id":"8","platform":"synthetic","title":"example 8","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"新北市","expected":"新北市","source_event_id":"9","platform":"synthetic","title":"example 9","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"彰化縣及南投縣","expected":"未標示","source_event_id":"10","platform":"synthetic","title":"example 10","url":"","date":"2027-01-02","type":"展覽","price":"","description":""},{"region":"","location":"金門縣","expected":"金門縣","source_event_id":"11","platform":"synthetic","title":"example 11","url":"","date":"2027-01-02","type":"展覽","price":"","description":""}];
    const catalog=normalizeCatalog(fixture);
    const cases=fixture.map(row=>{const actual=catalog.find(r=>r.id===JSON.stringify(["source","synthetic",row.source_event_id])).region;return {id:row.source_event_id,expected:row.expected,actual,pass:row.expected===actual};});
    const persona={prefs:{regions:["臺北市"],types:[]},favorites:{},read:{}};
    const rows=previewRows(catalog,{region:"臺北市",onlyMatching:true},persona);
    const expected=fixture.filter(x=>x.expected==="臺北市").map(x=>x.source_event_id).sort();
    const actual=rows.map(r=>JSON.parse(r.id)[2]).sort();
    cases.push({name:"Taipei local preference and filter excludes ambiguous venue",expected,actual,pass:JSON.stringify(expected)===JSON.stringify(actual)});
    cases.forEach(t=>console.log(JSON.stringify(t)));
    const pass=cases.filter(t=>t.pass).length,fail=cases.length-pass;console.log(JSON.stringify({pass,fail,scope:"synthetic local PWA consumer only"}));if(fail)throw new Error("ADOPTED_0800_region_ambiguity_FAILED");
    
  })(js);
  await (async function(inputSource) {
    "use strict";
    const fs=require("node:fs");
    const html=inputSource;
    const a=html.indexOf("function candidateReviewField("),b=html.indexOf("function resetCandidateReviewFilters(",a);
    if(a<0||b<a)throw Error("SOURCE_ANCHOR_MISSING");
    const source=html.slice(a,b);
    const prior=[{"title":"baseline","platform":"P","url":"https://example.invalid/baseline","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"old"}],cases=[["duplicate picker LKG",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"SYNTHETIC-1"},{"title":"second","platform":"P","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"SYNTHETIC-1"}],false],["numeric/string same id",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":7},{"title":"second","platform":"P","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"7"}],false],["duplicate nested LKG",[{"title":"first","platform":"label1","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"],"source_event_id":"1","platform_id":"TAIPEI121340"}},{"title":"second","platform":"label2","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"],"source_event_id":"1","platform_id":"TAIPEI121340"}}],false],["different picker platforms",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"1"},{"title":"second","platform":"Q","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"1"}],true],["different nested namespaces",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"],"source_event_id":"1","platform_id":"A"}},{"title":"second","platform":"P","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"],"source_event_id":"1","platform_id":"B"}}],true],["known unique picker",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"1"},{"title":"second","platform":"P","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"2"}],true],["legacy without stable ID",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]}},{"title":"second","platform":"P","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]}}],true],["mixed namespace no guess",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"]},"source_event_id":"1"},{"title":"second","platform":"P","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"],"source_event_id":"1","platform_id":"P"}}],true],["duplicate nested authoritative even different picker IDs",[{"title":"first","platform":"P","url":"https://example.invalid/first","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"],"source_event_id":"a","platform_id":"S"},"source_event_id":"1"},{"title":"second","platform":"P","url":"https://example.invalid/second","_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW","published":false,"formal_field_pass":false,"golden_accepted":false,"hold_reasons":["synthetic"],"source_event_id":"a","platform_id":"S"},"source_event_id":"2"}],false]];
    function harness(){
     const nodes=new Map();
     const node=id=>{if(!nodes.has(id))nodes.set(id,{hidden:false,textContent:"",classList:{closed:false,remove(){this.closed=true}}});return nodes.get(id);};
     let suspended=0,renders=0;
     const ctx=new Function("document","window","resetCandidateReviewFilters","renderCandidateReview","TextDecoder","URL",
       "let candidateReviewActive=false,candidateReviewRows=[],candidateReviewSelection=0;\n"+source+"\nreturn {loadCandidateReview,getRows:()=>candidateReviewRows,getActive:()=>candidateReviewActive};")(
       {getElementById:node,querySelector:node},{EventRadarV3Local:{suspend(){suspended++}}},()=>{},()=>{renders++},TextDecoder,URL);
     const loadRaw=body=>ctx.loadCandidateReview({target:{value:"",files:[new Blob([body])]}});
     return {ctx,node,loadRaw,suspended:()=>suspended,renders:()=>renders};
    }
    async function main(){
     let pass=0,fail=0;const log=t=>{console.log(JSON.stringify(t));t.pass?pass++:fail++;};
     for(const [name,rows,accepted] of cases){const h=harness();await h.loadRaw(JSON.stringify(prior));const before=h.ctx.getRows(),s=h.suspended(),r=h.renders();h.node("detail-modal").classList.closed=false;
      await h.loadRaw(JSON.stringify(rows));
      const changed=h.ctx.getRows()!==before;
      const preserved=!changed&&!h.node("detail-modal").classList.closed&&h.ctx.getActive()&&h.suspended()===s&&h.renders()===r&&h.node("candidate-review-msg").textContent.includes("匯入拒絕");
      const actualAccepted=changed&&h.ctx.getRows().length===rows.length;
      log({name,expectedAccepted:accepted,actualAccepted,preserved,pass:accepted?actualAccepted:preserved});
     }
     const h=harness();await h.loadRaw(JSON.stringify(cases[0][1]));log({name:"duplicate first import never switches mode",pass:!h.ctx.getActive()&&h.suspended()===0&&h.renders()===0});
     const legacy=harness();await legacy.loadRaw(JSON.stringify(cases.find(x=>x[0]==="legacy without stable ID")[1]));const before=legacy.ctx.getRows();
     await legacy.loadRaw("{");log({name:"malformed input preserves accepted legacy",pass:legacy.ctx.getRows()===before&&legacy.ctx.getActive()});
     console.log(JSON.stringify({pass,fail,scope:"synthetic local Blob candidate identity and LKG only"}));if(fail)throw new Error("ADOPTED_0800_review_duplicate_identity_FAILED");
    }
    await main();
    
  })(html);
  await (async function(inputSource) {
    "use strict";
    const fs=require("node:fs");
    const html=inputSource;
    const a=html.indexOf("function formalCardPriceSummary("),b=html.indexOf("function formalEventDetailEvidence(",a);
    if(a<0||b<a)throw Error("SOURCE_ANCHOR_MISSING");
    const stampStart=html.indexOf("function formalObservationStamp("),stampEnd=html.indexOf("    // L8: only an exact-source receipt",stampStart);
    if(stampStart<0||stampEnd<stampStart)throw Error("SOURCE_OBSERVATION_ANCHOR_MISSING");
    const summary=new Function("isCandidateOfficialUrl",html.slice(stampStart,stampEnd)+html.slice(a,b)+"\nreturn formalCardPriceSummary;")(raw=>{let url=new URL(raw);return url.protocol==="https:"&&!url.username&&!url.password;});
    const cases=[["一般票 NT$1,200NT$1,500","票價詳官方資訊"],["一般票 1,2001,500","票價詳官方資訊"],["一般票 NT$1,200,,1,500","票價詳官方資訊"],["一般票 1,200／／1,500","票價詳官方資訊"],["一般票 NT$1,200／","票價詳官方資訊"],["一般票 ／NT$1,200","票價詳官方資訊"],["一般票 1,200 1,500","票價詳官方資訊"],["一般票 12001500","票價詳官方資訊"],["一般票 1,200,1,500","票價詳官方資訊"],["一般票 1,20／1,500","票價詳官方資訊"],["一般入場票 NT$2,880／3,380／3,880／4,880；VIP 套票 NT$5,880／6,880","NT$2,880 起（詳官方）"],["一般票 NT$1,680、2,280；VIP 升級 NT$2,900","NT$1,680 起（詳官方）"],["一般票 1,200，1,500","票價詳官方資訊"],["一般票 1,200, 1,500","NT$1,200 起（詳官方）"],["一般票 1200元","NT$1,200 起（詳官方）"],["NT$1,200","NT$1,200（詳官方）"],["免費","免費（詳官方）"],["一般票 NT$1200／會員優惠 NT$500","票價詳官方資訊"]];
    const url="https://example.invalid/event";
    const row=price=>({url,price,formal_field_pass:true,golden_accepted:true,_formal_field_evidence:{price:{source:url,value:price,role:"EVENT_ADMISSION_PRICE",decision:"GOLDEN_ACCEPTED",accepted:true,observed_at:"2027-01-01T00:00:00Z"}}});
    let pass=0,fail=0;
    function check(label,event,expected){const prior=JSON.stringify(event),actual=summary(event),ok=actual===expected&&JSON.stringify(event)===prior;console.log(JSON.stringify({label,expected,actual,pass:ok}));ok?pass++:fail++;}
    for(const [price,expected] of cases)check(price,row(price),expected);
    const price="一般票 NT$1,200／1,500",unknown="票價詳官方資訊";
    for(const [label,mutate] of [["missing receipt",r=>delete r._formal_field_evidence],["value mismatch",r=>r._formal_field_evidence.price.value="其他"],["untrusted REVIEW",r=>r._formal_field_evidence.price.decision="REVIEW"],["wrong source",r=>r._formal_field_evidence.price.source="https://example.invalid/other"]]){const r=row(price);mutate(r);check(label,r,unknown);}
    console.log(JSON.stringify({pass,fail,scope:"synthetic formal price display only; no real data or source I/O"}));if(fail)throw new Error("ADOPTED_0800_formal_price_FAILED");
    
  })(html);
  await (async function(inputSource) {
    "use strict";
    const fs=require("node:fs");
    const html=inputSource;
    const fixture=n=>Array.from({length:n},(_,i)=>({title:"EVENT-"+String(i+1).padStart(3,"0"),url:"https://example.invalid/"+(i+1),platform:"P",type:"T"}));
    const cases=[{"name":"refresh shrinks page 3 to valid page 1","initial":130,"page":3,"ops":[{"rows":35}],"expect":{"page":1,"total":1,"count":35,"prev":true,"next":true,"first":1}},{"name":"refresh shrinks 3 to 2","initial":130,"page":3,"ops":[{"rows":80}],"expect":{"page":2,"total":2,"count":30,"prev":false,"next":true,"first":51}},{"name":"valid page 2 stays after refresh","initial":130,"page":2,"ops":[{"rows":110}],"expect":{"page":2,"total":3,"count":50,"prev":false,"next":false,"first":51}},{"name":"zero results stay page 1","initial":130,"page":3,"ops":[{"query":"not matched"}],"expect":{"page":1,"total":1,"count":0,"prev":true,"next":true,"first":null}},{"name":"search reduces 3→2","initial":130,"page":3,"ops":[{"query":"EVENT-0"}],"expect":{"page":2,"total":2,"count":49,"prev":false,"next":true,"first":51}},{"name":"explicit reset still first","initial":130,"page":3,"ops":[{"reset":true}],"expect":{"page":1,"total":3,"count":50,"prev":true,"next":false,"first":1}},{"name":"prev first boundary","initial":130,"page":1,"ops":[{"delta":-1}],"expect":{"page":1,"total":3,"count":50,"prev":true,"next":false,"first":1}},{"name":"next last boundary","initial":130,"page":3,"ops":[{"delta":1}],"expect":{"page":3,"total":3,"count":30,"prev":false,"next":true,"first":101}},{"name":"ordinary next","initial":130,"page":1,"ops":[{"delta":1}],"expect":{"page":2,"total":3,"count":50,"prev":false,"next":false,"first":51}},{"name":"ordinary prev","initial":130,"page":3,"ops":[{"delta":-1}],"expect":{"page":2,"total":3,"count":50,"prev":false,"next":false,"first":51}},{"name":"favorite preference shrinks page 3 to valid page 2","initial":130,"page":3,"ops":[{"favorite":true}],"expect":{"page":2,"total":2,"count":5,"prev":false,"next":true,"first":51}}];
    const cut=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i+a.length);if(i<0||j<i)throw Error("SOURCE_ANCHOR");return s.slice(i,j)};
    function run(s){return cases.map(t=>{const nodes={search:{value:""}},node=id=>nodes[id]??=Object.create(null);const render=cut(s,"function resetPageAndRender(","    // P30-L8 formal list summary")+cut(s,"function renderList(","function openDetail(");
    const mk=new Function("document","window","initial","startPage", "let allEvents=initial,filteredEvents=[],currentPage=startPage,readEvents=[];const PAGE_SIZE=50,filters={platforms:new Set(),types:new Set(),status:new Set(),regions:new Set()};const checkIsFav=title=>Number(title.slice(-3))<=55,eventRegion=()=>'',formalCardPriceSummary=()=>'';"+render+"\nreturn {applyFilters,resetPageAndRender,changePage,setRows:rows=>{allEvents=rows},setFavor:()=>filters.status.add('isFav'),page:()=>currentPage};");
    const ctx=mk({getElementById:node},{scrollTo(){}},fixture(t.initial),t.page);ctx.applyFilters();
    for(const op of t.ops){if("rows"in op){ctx.setRows(fixture(op.rows));ctx.applyFilters();}if("query"in op){node("search").value=op.query;ctx.applyFilters();}if(op.favorite){ctx.setFavor();ctx.applyFilters();}if(op.reset)ctx.resetPageAndRender();if("delta"in op)ctx.changePage(op.delta);}
    const body=node("event-list").innerHTML;const actual={page:ctx.page(),total:Number(node("page-info").textContent.match(/\/ (\d+) 頁/)[1]),count:(body.match(/class="card /g)||[]).length,prev:node("prev-btn").disabled,next:node("next-btn").disabled,first:Number(body.match(/EVENT-(\d+)/)?.[1])||null};return{name:t.name,expected:t.expect,actual,pass:JSON.stringify(actual)===JSON.stringify(t.expect)}})}
    
    const rows=run(html);rows.forEach(r=>console.log(JSON.stringify(r)));const pass=rows.filter(r=>r.pass).length,fail=rows.length-pass;console.log(JSON.stringify({pass,fail,scope:"synthetic exact source formal pagination only"}));if(fail)throw new Error("ADOPTED_0800_formal_pagination_FAILED");
    
  })(html);
  await (async function(inputSource) {
    "use strict";
    const fs=require("node:fs");
    const source=inputSource;
    const cases=[["invalid nonleap feb29","2027-02-29T12:00:00Z","2027-02-29",null,null],["invalid feb30","2028-02-30T09:00:00+08:00","2028-02-30",null,null],["invalid apr31","2027-04-31T09:00:00Z","2027-04-31",null,null],["invalid 24h","2027-01-02T24:00:00Z","2027-01-02",null,"2027-01-02"],["invalid calendar report date","2027-01-02T00:00:00Z","2027-13-42","2027-01-02T00:00:00Z",null],["valid leap day offset","2028-02-29T11:12:13+08:00","2028-02-29","2028-02-29T11:12:13+08:00","2028-02-29"],["valid UTC fractional","2027-01-02T11:12:13.123456Z","2027-01-02","2027-01-02T11:12:13.123456Z","2027-01-02"],["valid local minute offset","2027-01-02 11:12+08:00","2027-01-02","2027-01-02 11:12+08:00","2027-01-02"],["valid negative offset","2027-01-02T11:12:13-05:00","2027-01-02","2027-01-02T11:12:13-05:00","2027-01-02"],["no timezone","2027-01-02T11:12:13",null,null,null],["date only","2027-01-02","2027-01-02",null,"2027-01-02"],["zero year","0000-01-02T11:12:13Z","0000-01-02",null,null],["report array coercion","2027-01-02T00:00:00Z",["2027-01-02"],"2027-01-02T00:00:00Z",null]];
    const cut=s=>{const a=s.indexOf("  const STATES ="),b=s.indexOf("  function taipei(",a);if(a<0||b<a)throw Error("SOURCE_ANCHOR");return s.slice(a,b)};
    function run(x){
     const {summarize}=new Function(cut(x)+"\nreturn {summarize};")();
     const rows=cases.map(([name,stamp,report,valid,validReport])=>{const feed=[{title:'fixture',published:true,scraped_at:stamp}],status={reportDate:report,publisherStatus:{state:"SUCCESS",last_verified_at:stamp,last_success:stamp,last_attempt:stamp,counts:{added:3,retained:2}},production:{eventFeedReleaseState:"HARD_HOLD_NO_PUBLICATION"}};const orig=JSON.stringify([feed,status]);const v=summarize(feed,status);const actual={observed:v.lastObserved,verified:v.lastVerified,success:v.lastSuccess,attempt:v.lastAttempt,report:v.statusReportDate,hold:v.state,counts:v.counts,unchanged:JSON.stringify([feed,status])===orig,ttl:v.ttlAuthority};const expected={observed:valid,verified:valid,success:valid,attempt:valid,report:validReport,hold:"HOLD",counts:{added:3,changed:null,retained:2,rejected:null},unchanged:true,ttl:"NOT_AVAILABLE_NO_TRUSTED_GATEWAY"};return {name,expected,actual,pass:JSON.stringify(expected)===JSON.stringify(actual)}});
     const feed=[{title:'fixture invalid timestamp',published:true,scraped_at:"2027-02-30T11:12:13Z"},{title:'fixture valid timestamp',published:true,scraped_at:"2027-02-28T10:00:00Z"},{title:'fixture unpublished',published:false,scraped_at:"2027-03-04T10:00:00Z"}];
     const summary=summarize(feed,{production:{eventFeedReleaseState:"HARD_HOLD_NO_PUBLICATION"}});const actual=summary.lastObserved,expected="2027-02-28T10:00:00Z";rows.push({name:"invalid newer observation does not eclipse valid published source",actual,expected,pass:actual===expected&&summary.publishedCount===2&&summary.state==="HOLD"});return rows;
    }
    
    const rows=run(source);rows.forEach(r=>console.log(JSON.stringify(r)));const pass=rows.filter(r=>r.pass).length,fail=rows.length-pass;console.log(JSON.stringify({pass,fail,scope:"synthetic exact read-only freshness summary only"}));if(fail)throw new Error("ADOPTED_0800_freshness_calendar_FAILED");
    
  })(js);
  await (async function(inputSource) {
    "use strict";
    const fs=require("node:fs");
    const source=inputSource;
    const cases=[
    ["invalid feb29",["2027-02-29T12:00:00Z"],null],
    ["invalid feb30",["2028-02-30T12:00:00+08:00"],null],
    ["invalid apr31",["2027-04-31T12:00:00Z"],null],
    ["invalid 24h",["2027-01-02T24:00:00Z"],null],
    ["valid leap day",["2028-02-29T12:00:00+08:00"],"2028-02-29T12:00:00+08:00"],
    ["valid microseconds",["2027-01-02T12:00:00.123456Z"],"2027-01-02T12:00:00.123456Z"],
    ["valid minute offset",["2027-01-02 12:00+08:00"],"2027-01-02 12:00+08:00"],
    ["timezone missing",["2027-01-02T12:00:00"],null],
    ["date only",["2027-01-02"],null],
    ["zero year",["0000-01-02T12:00:00Z"],null],
    ["invalid newer no eclipse",["2027-02-30T10:00:00Z","2027-02-28T10:00:00Z"],"2027-02-28T10:00:00Z"]
    ];
    const cut=(x,a,b)=>{const i=x.indexOf(a),j=x.indexOf(b,i+a.length);if(i<0||j<i)throw Error("SOURCE_ANCHOR");return x.slice(i,j)};
    function run(x){
     const projectionStart=x.includes("function formalObservationStamp(")?"// Read-only local freshness floor;":"function projectFormalRows(";
     const source=cut(x,"const REGIONS","function setMark(")+cut(x,"const commitVersion =","function reminderPoint(")+cut(x,projectionStart,"function bindLocalPanel(");
     const {projectFormalRows,commitVersion}=new Function("transact",source+"\nreturn {projectFormalRows,commitVersion};")((db,write,fn)=>fn(db.catalog,db.persona,{put(value,key){db[key]=value;db.puts++;}}));
     const row=(stamp,i)=>({platform:"synthetic",source_event_id:String(i+1),title:"fixture "+i,scraped_at:stamp,published:true,formal_field_pass:false,url:"https://example.invalid/"+(i+1),date:"2027-02-28",type:"展覽"});
     const project=stamps=>projectFormalRows(stamps.map(row),()=>"",()=>false,0);
     const rows=cases.map(([name,stamps,expectedText])=>{const raw=stamps.map(row),prior=JSON.stringify(raw);const result=projectFormalRows(raw,()=>"",()=>false,0);const expected=expectedText===null?null:Date.parse(expectedText),actual=result.feedStamp;return {name,expected,actual,pass:actual===expected&&result.rows.length===raw.length&&JSON.stringify(raw)===prior&&result.rows.every(r=>r.reminders.length===0)};});
     const local=project(["2027-02-30T10:00:00Z","2027-02-28T10:00:00Z"]),incoming=project(["2027-03-01T10:00:00Z"]);const db={catalog:{...local,version:"old"},persona:{prefs:{regions:[],types:[],notices:false},favorites:{},read:{},notices:{}},puts:0};const result=commitVersion(db,{...incoming,version:"new"},"old",1);
     rows.push({name:"actual local LKG guard allows valid subsequent snapshot",actual:result.status,puts:db.puts,expected:"applied",pass:result.status==="applied"&&db.catalog.version==="new"&&db.puts===2});
     return rows;
    }
    
    const rows=run(source);rows.forEach(r=>console.log(JSON.stringify(r)));const pass=rows.filter(r=>r.pass).length,fail=rows.length-pass;console.log(JSON.stringify({pass,fail,scope:"synthetic exact local projection + LKG guard only, in-memory transact stub"}));if(fail)throw new Error("ADOPTED_0800_local_projection_time_FAILED");
    
  })(js);
  console.log("PASS ADOPTED_0800_EIGHT_BOUNDED_REGRESSIONS");
}

async function testKeywordEditMerge(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1], checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const shared=new Map([['myKeywords',JSON.stringify(['Alpha','Beta'])]]);
  const rows=['Alpha','Beta','Gamma','Delta','Epsilon','Zeta'].map((title,i)=>({title,platform:'Fixture',type:'Test',url:'https://example.invalid/keyword/'+i,source_event_id:String(i),scraped_at:'2026-12-16T01:00:00Z'}));
  async function mount() {
    const ui=browserContext(makeClock(),async()=>response(rows));
    ui.context.localStorage={getItem:key=>shared.get(key),setItem:(key,value)=>shared.set(key,value)};
    vm.runInContext(inline,ui.context);await ui.context.init();
    const run=code=>vm.runInContext(code,ui.context);
    run("filters.status.add('isFav');applyFilters()");
    const add=value=>{const input=ui.context.document.getElementById('keyword-input');input.value=value;input.onkeypress({key:'Enter',target:input});};
    return {ui,run,add,remove:i=>ui.context.removeKeyword(i),keywords:()=>Array.from(run('myKeywords')),visible:()=>Array.from(run('filteredEvents.map(e=>e.title)'))};
  }
  const saved=()=>JSON.parse(shared.get('myKeywords'));
  const A=await mount(),B=await mount(),C=await mount();
  A.add('Gamma');
  check('first add persisted',()=>assert.deepEqual(saved(),['Alpha','Beta','Gamma']));
  B.remove(0);
  check('stale deletion preserves other tab addition',()=>assert.deepEqual(saved(),['Beta','Gamma']));
  check('deleted keyword no longer matches; other add visible',()=>assert.deepEqual(B.visible(),['Beta','Gamma']));
  C.add('Delta');
  check('stale addition does not resurrect removed keyword',()=>assert.deepEqual(saved(),['Beta','Gamma','Delta']));
  check('stale addition current UI coherent',()=>assert.deepEqual(C.keywords(),['Beta','Gamma','Delta']));
  C.add('Alpha');
  check('explicit re-add succeeds despite old tabs',()=>assert.deepEqual(saved(),['Beta','Gamma','Delta','Alpha']));
  A.remove(1);
  check('remove binds clicked old Beta not latest index',()=>assert.deepEqual(saved(),['Gamma','Delta','Alpha']));
  A.add('Gamma');
  check('duplicate add leaves exact order and uniqueness',()=>assert.deepEqual(saved(),['Gamma','Delta','Alpha']));
  const D=await mount(),E=await mount();
  D.ui.context.localStorage.setItem=()=>{throw Error('synthetic write failure');};D.add('Epsilon');
  check('failed save remains usable locally',()=>assert.ok(D.keywords().includes('Epsilon')));
  E.remove(1);
  check('independent remove while D save failed',()=>assert.deepEqual(saved(),['Gamma','Alpha']));
  D.ui.context.localStorage.setItem=(key,value)=>shared.set(key,value);D.add('Zeta');
  check('next explicit edit preserves independent delete without silently retrying failed add',()=>assert.deepEqual(saved(),['Gamma','Alpha','Zeta']));
  D.add('Epsilon');
  check('explicit retry persists prior failed keyword',()=>assert.deepEqual(saved(),['Gamma','Alpha','Zeta','Epsilon']));
  const F=await mount();
  shared.set('myKeywords',JSON.stringify(['Alpha','Zeta','Delta']));
  F.ui.context.localStorage.getItem=()=>{throw Error('synthetic read failure');};F.remove(0);
  check('unknown storage cannot be overwritten',()=>assert.deepEqual(saved(),['Alpha','Zeta','Delta']));
  check('failed read local removal usable',()=>assert.ok(!F.keywords().includes('Gamma')));
  F.ui.context.localStorage.getItem=key=>shared.get(key);F.add('Beta');
  check('pending exact deletion absent remains no-op, new add retained',()=>assert.deepEqual(saved(),['Alpha','Zeta','Delta','Beta']));
  const G=await mount();
  check('reloaded preferences and matching count coherent',()=>{assert.deepEqual(G.keywords(),['Alpha','Zeta','Delta','Beta']);assert.equal(G.visible().length,4);});
  shared.set('myKeywords',JSON.stringify(['Alpha','Alpha','alpha']));
  const H=await mount();H.remove(0);
  check('legacy duplicate removes one exact value and preserves case',()=>assert.deepEqual(saved(),['Alpha','alpha']));
  shared.set('myKeywords','{');H.add('Beta');
  check('malformed old preference recovers with only explicit new edit',()=>assert.deepEqual(saved(),['Beta']));
  for(const item of checks)console.log(JSON.stringify(item));
  const passed=checks.filter(x=>x.pass).length;
  assert.equal(passed,checks.length,'keyword edit merge '+passed+'/'+checks.length);
}

async function testLocalPreferenceFieldIntent(local) {
  const {bindLocalPanel,openDB,getLocal,savePersonal}=local;
  const {webcrypto}=require('node:crypto');
  const factory=testFactory(),db=await openDB(factory),wall=Date.parse('2026-12-14T12:00:00+08:00');
  const row=(id,type,location)=>({source_event_id:id,platform:'fixture',title:'Fixture '+id,type,location,url:'https://example.invalid/event/'+id,date:'2027-01-01',scraped_at:'2026-12-14T10:00:00+08:00'});
  const rows=[row('a','展覽','臺北市'),row('b','音樂','新北市')];
  async function mount(raw) {
    const ui=browserContext(makeClock(),()=>assert.fail('preference edit cannot fetch'));
    const panel=bindLocalPanel(ui.context.document,{factory,crypto:webcrypto,clock:()=>wall,mono:()=>0,arm:()=>assert.fail('preference edit cannot schedule')});
    await panel.activate(raw,()=>'',undefined,raw?{epoch:1,wall,mono:0}:undefined);
    const node=id=>ui.nodes.get('v3-local-'+id);
    const set=(id,values)=>{const n=node(id);for(const option of n.children)option.selected=values.includes(option.value);};
    const values=()=>({regions:node('regions').children.filter(n=>n.selected).map(n=>n.value),types:node('types').children.filter(n=>n.selected).map(n=>n.value),notices:node('notices').checked});
    const edit=(patch)=>{for(const [key,value] of Object.entries(patch)){if(key==='notices')node(key).checked=value;else set(key,value);}node('preferences').listeners.input({});};
    const submit=()=>{for(const id of ['regions','types'])node(id).selectedOptions=node(id).children.filter(o=>o.selected);node('preferences').listeners.submit({preventDefault(){}});};
    return {node,edit,submit,values};
  }
  const A=await mount(rows),B=await mount();
  const settle=async()=>{for(let i=0;i<8;i++)await flush();};
  const prefs=async()=>(await getLocal(db)).persona.prefs;
  const checks=[],check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  B.edit({regions:['新北市'],types:['音樂']});B.submit();await settle();
  const first=await prefs();check('B explicit fields persist',()=>assert.deepEqual(first,{regions:['新北市'],types:['音樂'],notices:false}));
  A.edit({notices:true});A.submit();await settle();
  const second=await prefs();check('stale A notice-only keeps B fields',()=>assert.deepEqual(second,{regions:['新北市'],types:['音樂'],notices:true}));
  check('A clean form refreshes untouched fields',()=>assert.deepEqual(A.values(),second));
  B.edit({regions:['臺北市']});B.submit();await settle();
  const third=await prefs();check('B explicit region replacement preserves A notice',()=>assert.deepEqual(third,{regions:['臺北市'],types:['音樂'],notices:true}));
  A.edit({types:[]});A.submit();await settle();
  const fourth=await prefs();check('explicit clear type keeps current region',()=>assert.deepEqual(fourth,{regions:['臺北市'],types:[],notices:true}));
  const C=await mount(),D=await mount();
  D.edit({regions:['新北市']});D.submit();await settle();
  C.edit({regions:[]});C.edit({regions:['臺北市']});C.submit();await settle();
  const fifth=await prefs();check('reverted field does not overwrite other tab value',()=>assert.deepEqual(fifth,{regions:['新北市'],types:[],notices:true}));
  const E=await mount();
  E.edit({notices:false});E.submit();E.edit({notices:true});E.submit();await settle();
  const sixth=await prefs();check('queued same-tab revert remains explicit',()=>assert.equal(sixth.notices,true));
  const F=await mount();
  F.edit({regions:['臺北市']});F.submit();F.edit({regions:['新北市']});F.submit();await settle();
  const reversal=await prefs();check('queued region revert remains explicit',()=>assert.deepEqual(reversal.regions,['新北市']));
  const G=await mount();
  G.edit({types:['展覽']});factory.rejectNextWrite();G.submit();G.edit({types:['音樂']});G.submit();await settle();
  const afterFailed=await prefs();check('queued submission after failed prior saves intended replacement',()=>assert.deepEqual(afterFailed.types,['音樂']));
  const persisted=await getLocal(db);
  factory.setLegacyPersona({...persisted.persona,prefs:{regions:['未知縣市'],types:['未標示'],notices:true}});
  const H=await mount();H.edit({notices:false});H.submit();await settle();
  const legacy=await prefs();check('notice edit does not clear undisplayed historical constraints',()=>assert.deepEqual(legacy,{regions:['未知縣市'],types:['未標示'],notices:false}));
  await savePersonal(db,{type:'sort',value:'title'});
  await savePersonal(db,{type:'prefs',values:{regions:[],types:['展覽'],notices:false}});
  const seventh=await prefs();check('direct full preference API and sort retained',()=>assert.deepEqual(seventh,{regions:[],types:['展覽'],notices:false,sort:'title'}));
  for(const item of checks)console.log(JSON.stringify(item));
  const passed=checks.filter(x=>x.pass).length;
  assert.equal(passed,checks.length,'local preference field intent '+passed+'/'+checks.length);
}

async function testFormalCardLiteralDisplay(html) {
  const inline=/<script>([^]*?)<\/script>/.exec(html)[1], checks=[];
  const check=(label,fn)=>{try{fn();checks.push({label,pass:true});}catch(e){checks.push({label,pass:false,error:e.message});}};
  const feed=[{title:'演出 <Encore> & 夏日',platform:'A & B',type:'音樂 <Live>',date:'2027-01-01 <Evening>',location:'城市劇院 & 廣場',
    img_url:'https://example.invalid/poster?name="春日"&size=1',url:'https://example.invalid/a',source_event_id:'a',scraped_at:'2026-12-16T01:00:00Z'},
    {title:'普通活動',platform:'Fixture',type:'Test',url:'https://example.invalid/b',source_event_id:'b',scraped_at:'2026-12-16T01:00:00Z'}];
  const ui=browserContext(makeClock(),async()=>response(JSON.parse(JSON.stringify(feed))));
  vm.runInContext(inline,ui.context);await ui.context.init();
  const list=()=>ui.nodes.get('event-list').innerHTML;
  check('literal event title kept as text',()=>assert.match(list(),/演出 &lt;Encore&gt; &amp; 夏日/));
  check('literal platform label kept as text',()=>assert.match(list(),/A &amp; B/));
  check('literal category kept as text',()=>assert.match(list(),/音樂 &lt;Live&gt;/));
  check('literal date kept as text',()=>assert.match(list(),/2027-01-01 &lt;Evening&gt;/));
  check('literal location kept as text',()=>assert.match(list(),/城市劇院 &amp; 廣場/));
  check('image attribute spelling preserved as markup text',()=>assert.ok(list().includes('src="https://example.invalid/poster?name=&quot;春日&quot;&amp;size=1"')));
  check('ordinary row and card handler retained',()=>{assert.match(list(),/普通活動/);assert.match(list(),/openDetailRow\(\d+,0\)/);assert.match(list(),/openDetailRow\(\d+,1\)/);});
  check('raw formal row exact unaffected',()=>assert.deepEqual(JSON.parse(vm.runInContext('JSON.stringify(allEvents)',ui.context)),feed));
  for(const item of checks)console.log(JSON.stringify(item));
  const passed=checks.filter(x=>x.pass).length;
  assert.equal(passed,checks.length,'formal card literal display '+passed+'/'+checks.length);
}

async function main() {
  await testLocalPreferenceFieldIntent(require('../../docs/pwa-freshness.js').v3Local);
  // The legacy platform report date is NOT last_success or last_attempt.
  const base = summarize(published, held);
  assert.equal(base.state, "HOLD");
  assert.equal(base.publishedCount, 1);
  assert.equal(base.lastObserved, published[0].scraped_at);
  assert.equal(base.lastVerified, null);
  assert.equal(base.lastSuccess, null);
  assert.equal(base.lastAttempt, null);
  assert.equal(base.counts.added, null);
  assert.equal(base.ttlAuthority, "NOT_AVAILABLE_NO_TRUSTED_GATEWAY");
  const panel = { textContent: "" };
  renderSummary(base, panel);
  assert.match(panel.textContent, /正式已發布 1 筆/);
  assert.match(panel.textContent, /最後實際驗證：未提供/);
  assert.match(panel.textContent, /全域 TTL：尚無可信 Gateway 判定/);
  assert.match(panel.textContent, /HOLD/);

  // A future telemetry receipt may be displayed but never authorizes dispatch.
  const telemetry = {
    publisherStatus: {
      state: "RUNNING", last_success: "2026-11-10T07:00:00Z",
      last_attempt: "2026-11-10T09:00:00Z",
      last_verified_at: "2026-11-10T08:30:00Z",
      counts: { added: 2, changed: 1, retained: 7, rejected: 3 }
    }
  };
  const future = summarize(published, telemetry);
  assert.equal(future.state, "RUNNING");
  assert.deepEqual(future.counts, { added: 2, changed: 1, retained: 7, rejected: 3 });
  assert.equal(summarize(published, { ...telemetry, ...held }).state, "HOLD");
  assert.equal(summarize(published, {
    publisherStatus: { state: "SUCCESS", last_success: "2026-11-10" }
  }).lastSuccess, null);
  assert.equal(summarize([{ title: 'fixture', published: true, scraped_at: "bad" }], held).lastObserved, null);
  assert.equal(summarize([{ title: 'fixture unpublished', published: false }, { title: 'fixture published', published: true }], held).publishedCount, 1);
  assert.throws(() => summarize({}, held), /READONLY_SCHEMA_HOLD/);
  assert.throws(() => summarize([], []), /READONLY_SCHEMA_HOLD/);

  // Runtime reads exactly two same-origin published JSON files, no runner calls.
  const calls = [];
  global.document = {
    getElementById(id) { return id === "pwa-freshness-detail" ? panel : null; }
  };
  global.fetch = async (url, options) => {
    calls.push({ url, options });
    if (url.startsWith("./data.json?")) return { ok: true, status: 200, json: async () => published };
    if (url.startsWith("./platform_status.json?")) return { ok: true, status: 200, json: async () => held };
    throw new Error("UNEXPECTED_NETWORK_TARGET");
  };
  const loaded = await refresh();
  assert.equal(loaded.state, "HOLD");
  assert.equal(calls.length, 2);
  assert.ok(calls.every(x => x.options.cache === "no-store"));
  assert.ok(calls.every(x => /^\.\/(data|platform_status)\.json\?read_only=\d+$/.test(x.url)));

  calls.length = 0;
  global.fetch = async url => {
    calls.push(url);
    return { ok: false, status: 429 };
  };
  assert.equal(await refresh(), null);
  assert.equal(calls.length, 2);
  assert.match(panel.textContent, /FAIL\/UNKNOWN/);

  // One failed response must not release the single-flight guard while the
  // other response or its JSON body is outstanding. Exercise either side.
  for (const failedName of ["data", "platform_status"]) {
    calls.length = 0;
    let finishSibling;
    const slowBody = new Promise(resolve => { finishSibling = resolve; });
    global.fetch = async url => {
      calls.push(url);
      if (url.startsWith("./" + failedName + ".json?")) {
        return { ok: false, status: 429 };
      }
      return { ok: true, status: 200, json: () => slowBody };
    };
    const first = refresh();
    await new Promise(resolve => setImmediate(resolve));
    const joined = refresh();
    assert.equal(joined, first, "failed half must not release in-flight pair");
    assert.equal(calls.length, 2, "no second request pair while sibling is pending");
    finishSibling(failedName === "data" ? held : published);
    assert.equal(await first, null);
    assert.match(panel.textContent, /FAIL\/UNKNOWN/);
    // A fully settled failure must permit a fresh successful user refresh.
    calls.length = 0;
    global.fetch = async url => {
      calls.push(url);
      return { ok: true, status: 200, json: async () =>
        url.startsWith("./data.json?") ? published : held };
    };
    assert.equal((await refresh()).state, "HOLD");
    assert.equal(calls.length, 2);
    assert.match(panel.textContent, /正式已發布 1 筆/);
  }
  console.log("PASS PUB_OD_02_ASYMMETRIC_FAILURE_SINGLE_FLIGHT_RECOVERY");

  const html = fs.readFileSync(path.join(__dirname, "../../docs/index.html"), "utf8");
  await testFormalCardLiteralDisplay(html);
  const js = fs.readFileSync(path.join(__dirname, "../../docs/pwa-freshness.js"), "utf8");
  assert.equal((html.match(/id="pwa-freshness-detail"/g) || []).length, 1);
  assert.equal((html.match(/src="pwa-freshness\.js"/g) || []).length, 1);
  assert.match(html, /await init\(\)/); // existing pull-to-refresh still fetches formal data.
  assert.match(html, /fetch\(`data\.json\?t=\$\{timestamp\}`/);
  assert.doesNotMatch(js, /repository_dispatch|workflow_dispatch|api\.github\.com|Authorization\s*:|github_pat_|ghp_/);
  assert.doesNotMatch(js, /tpac\.org|tainex\.com|famiticket\.com/);
  // Reopening a cached PWA must refresh the real event cards as well as
  // the status panel. Initial pageshow must not duplicate inline init().
  const lifecycle = {};
  const lifecyclePanel = { textContent: "" };
  const fakeDocument = {
    visibilityState: "visible",
    getElementById(id) { return id === "pwa-freshness-detail" ? lifecyclePanel : null; },
    addEventListener(name, callback) { lifecycle[name] = callback; }
  };
  let cardReads = 0;
  let statusReads = 0;
  const fakeWindow = {
    init: async () => { cardReads += 1; },
    addEventListener(name, callback) { lifecycle[name] = callback; }
  };
  vm.runInNewContext(js, {
    window: fakeWindow, document: fakeDocument,
    AbortController, setTimeout, clearTimeout,
    fetch: async url => {
      statusReads += 1;
      return { ok: true, status: 200, json: async () =>
        url.startsWith("./data.json?") ? published : held };
    }
  }, { filename: "docs/pwa-freshness.js" });
  const settled = () => new Promise(resolve => setImmediate(resolve));
  lifecycle.pageshow({ persisted: false });
  await settled();
  assert.equal(cardReads, 0, "initial load already calls init()");
  lifecycle.pageshow({ persisted: true });
  await settled();
  assert.equal(cardReads, 1, "BFCache restore refreshes event cards");
  lifecycle.visibilitychange();
  await settled();
  assert.equal(cardReads, 2, "foreground resume refreshes event cards");
  fakeDocument.visibilityState = "hidden";
  lifecycle.visibilitychange();
  await settled();
  assert.equal(cardReads, 2, "background transition does not refresh cards");
  assert.ok(statusReads >= 4, "read-only status/data remain refreshed");
  assert.doesNotMatch(js, /repository_dispatch|workflow_dispatch|api\\.github\\.com|Authorization\\s*:|github_pat_|ghp_/);
  console.log("PASS PUB_OD_02_BFCACHE_FOREGROUND_FORMAL_CARDS_REFRESH");
  await testCandidateFileSelectionOrder(html);
  await testCandidateDetailCallbackBinding(html);
  await testFormalRefreshShapeContract(html);
  await testFormalObservationRegression(html);
  await testFormalReadProjection(html);
  await testFormalObservationPresentation(html);
  await testFormalDetailRefreshBinding(html);
  await testFormalCardDetailIdentity(html);
  await testReceiptObservationCalendar(html);
  await testFormalDisappearedFacetsCanBeCleared(html);
  await testFreshnessFormalSchemaParity(html,js);
  await testFreshnessFormalObservationParity(html,js);
  await testFormalReadKeyAuthority(html);
  await testFormalDetailLinkAvailability(html);
  await testFormalReadReceiptMerge(html);
  await testKeywordEditMerge(html);
  await testBoundedReads(html, js);
  await testLocalPreferenceIsolation(html);
  await testOptionalNotificationIsolation(html);
  await testLocalV3();
  await testLocalSortControl(html);
  await testLocalSortSameSnapshot(require('../../docs/pwa-freshness.js').v3Local);
  await testPendingPreferenceEdits(require('../../docs/pwa-freshness.js').v3Local);
  await testMissingFavoriteShelf(html);
  await testStaleFavoriteCardDoesNotCreateGhost();
  await testLocalPreferenceReasons(html);
  await testLocalDiscoveryFacets(html);
  await testLocalCalendarDay(html);
  await testLocalResultPages(html);
  await testPaginationTracksResultPreferences();
  await testOfflineActivityDetails();
  await testUnreadNoticeInbox(html);
  await testLocalReminderProofBinding(require('../../docs/pwa-freshness.js').v3Local);
  await testLocalDueReminders();
  await testOfflineColdShell(html,js);
  await testAdopted0800CumulativeRepairs(html, js);
  console.log("PASS PUB_OD_02_READONLY_PWA_FRESHNESS_REGRESSION");
}
main().catch(err => { console.error(err); process.exitCode = 1; });
