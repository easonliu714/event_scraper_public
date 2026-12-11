'use strict';
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const assert = require('node:assert/strict');

const root = process.argv[2];
const mode = process.argv[3] || '--repaired';
assert.ok(['--repaired','--legacy-loopback-probe','--preflight-only'].includes(mode));
const resolverRules = mode === '--legacy-loopback-probe'
  ? '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost'
  : '--host-resolver-rules=EXCLUDE 127.0.0.1, EXCLUDE localhost, MAP * ~NOTFOUND';
const expected = JSON.parse(fs.readFileSync(path.join(root,'data.json'),'utf8'));
assert.equal(expected.length,1);
const typing = { '/':'text/html; charset=utf-8', '/pwa-freshness.js':'application/javascript', '/data.json':'application/json', '/platform_status.json':'application/json', '/manifest.json':'application/manifest+json' };
let denied=false, sent=0, terminal=0;
const server=http.createServer((req,res)=>{
  const p=new URL(req.url,'http://localhost').pathname;
  const type=typing[p];
  if (req.method!=='GET' || !type) return res.writeHead(404).end();
  if (p==='/data.json') {
    if (denied) { terminal++; return res.writeHead(429,{'Cache-Control':'no-store'}).end('429'); }
    sent++;
  }
  res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-store','Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; form-action 'none'"});
  res.end(fs.readFileSync(path.join(root,p==='/'?'index.html':p.slice(1))));
});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn,label){
  const stop=Date.now()+12000;
  while(Date.now()<stop) {
    try { const x=await fn(); if(x) return x; }
    catch (e) { if (!/Execution context was destroyed|Cannot find context with specified id/.test(e.message)) throw e; }
    await wait(60);
  }
  throw new Error('TIMEOUT '+label);
}
async function main(){
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const origin='http://127.0.0.1:'+server.address().port;
  const preflight=await fetch(origin+'/');
  assert.ok(preflight.ok,'exact candidate loopback server should respond before Chrome starts');
  assert.equal(await preflight.text(),fs.readFileSync(path.join(root,'index.html'),'utf8'));
  if (mode === '--preflight-only') {
    console.log('PASS_LOOPBACK_EXACT_HTML_WITHOUT_CHROME');
    server.close();
    return;
  }
  const chrome = process.env.CHROME_BIN || execFileSync('sh', ['-c', 'command -v google-chrome || command -v chromium'], {encoding:'utf8'}).trim();
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'eventradar-chrome-'));
  const proc=spawn(chrome, ['--headless=new','--no-sandbox','--disable-dev-shm-usage','--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--no-default-browser-check','--no-proxy-server',resolverRules,'--remote-debugging-port=0','--remote-debugging-address=127.0.0.1','--user-data-dir='+dir,'about:blank'],{stdio:'ignore'});
  let ws;
  try {
    const port=await until(()=>{try{return +fs.readFileSync(path.join(dir,'DevToolsActivePort'),'utf8').split('\n')[0];}catch{return null;}},'Chrome devtools');
    const base='http://127.0.0.1:'+port;
    const tab=(await (await fetch(base+'/json/list')).json()).find(t=>t.type==='page');
    assert.ok(tab);
    ws=new WebSocket(tab.webSocketDebuggerUrl);
    await new Promise((r,j)=>{ws.addEventListener('open',r,{once:true});ws.addEventListener('error',j,{once:true});});
    let seq=0;
    const pending=new Map();
    ws.addEventListener('message',e=>{const m=JSON.parse(e.data);const p=pending.get(m.id);if(!p)return;pending.delete(m.id); clearTimeout(p.timer); if(m.error)p.reject(Error(JSON.stringify(m.error))); else p.resolve(m.result);});
    const call=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;const timer=setTimeout(()=>{pending.delete(id);reject(Error('CDP timed out: '+method));},22000);pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}));});
    const run=async expression=>{const x=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(x.exceptionDetails)throw Error(JSON.stringify(x.exceptionDetails));return x.result.value;};
    await call('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:2,mobile:true});
    await call('Page.enable');
    const nav=await call('Page.navigate',{url:origin+'/'});
    if (mode === '--legacy-loopback-probe') {
      assert.equal(nav.errorText,'net::ERR_NAME_NOT_RESOLVED');
      console.log('PASS_LEGACY_RULE_REPRODUCES_LOOPBACK_ERR_NAME_NOT_RESOLVED');
      return;
    }
    assert.equal(nav.errorText,undefined);
    await until(()=>run("document.querySelector('#pwa-freshness-detail')?.textContent.includes('HOLD（') && Boolean(document.querySelector('#event-list .card'))"),'frozen card and HOLD');
    assert.equal(await run("document.querySelectorAll('#event-list .card').length"),expected.length);
    assert.equal(await run("document.querySelector('#event-list .card').textContent.includes("+JSON.stringify(expected[0].title)+")"),true);
    console.log('PASS_CHROMIUM_FROZEN_FEED_CARD_AND_HOLD');
    denied=true;
    await run('Promise.all([window.init(),window.init(),window.init()]).then(()=>true)');
    assert.equal(terminal,1);
    assert.equal(await run("document.querySelector('#update-time').textContent.includes('暫未能重新讀取') && Boolean(document.querySelector('#event-list .card'))"),true);
    console.log('PASS_CHROMIUM_SINGLE_FLIGHT_429_RETAINS_CARD');
    denied=false;
    const before=sent;
    await run('Promise.all([window.init(),window.init(),window.init()]).then(()=>true)');
    assert.equal(sent-before,1);
    assert.equal(await run("!document.querySelector('#update-time').textContent.includes('暫未能重新讀取') && Boolean(document.querySelector('#event-list .card'))"),true);
    console.log('PASS_CHROMIUM_NEXT_REFRESH_RECOVERS_WITHOUT_RELOAD');
    console.log('browser='+execFileSync(chrome,['--version'],{encoding:'utf8'}).trim()+' official_source_gets=0 android_hardware=false');
  } finally { if(ws)ws.close(); proc.kill(); server.close(); }
}
main().catch(e=>{console.error(e);process.exitCode=1;server.close();});
