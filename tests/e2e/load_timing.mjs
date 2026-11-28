// 첫 진입 시간·받은 양 재기 (수동 실행) — 느린 망(기본 12Mbps·지연 40ms), 캐시 끔, 경로마다 새로 열기.
//   node tests/e2e/load_timing.mjs                                  # 홈·발굴·팀·공연장·도시, 2번씩 가운데 값
//   node tests/e2e/load_timing.mjs --runs 3 --mbps 12 --out 결과.json --routes home,discover
//   node tests/e2e/load_timing.mjs --base https://leegmyung.github.io/gigle-research/dashboard.html   # 배포본
//   node tests/e2e/load_timing.mjs --no-slim     # 날씬한 파일(meta.app_slim)을 안 쓰는 예전 방식으로 (전후 비교, 파일은 안 건드림)
// --base 를 안 주면 docs/ 를 gzip 로컬 서버(STATIC_GZIP=1, GitHub Pages 처럼)로 띄운다. 받은 양 = 압축된 그대로 받은 바이트.
// '그려짐' = cdp.mjs READY_EXPR(본문이 채워지고 바쁨 표시가 꺼짐). 그 뒤 3초 동안 뒤에서 받은 양도 따로 적는다.
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { BOOT_LIMIT_MS, READY_EXPR, connectChrome, findChrome, removeProfile, sleep, waitUntil } from './cdp.mjs';
import { median, networkProfile, summarizeTransfers } from './load_rules.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const DEFAULT_ROUTES = ['home', 'discover', `team/${encodeURIComponent('포져군단')}`, 'venues', 'cities'];
const AFTER_READY_MS = 3000;
const KB = 1024;

function parseArgs(argv) {
  const o = { base: '', routes: DEFAULT_ROUTES, runs: 2, mbps: 12, latency: 40, out: '', chrome: '', noSlim: false };
  for (let i = 0; i < argv.length; i += 2) {
    const [k, v] = [argv[i], argv[i + 1]];
    if (k === '--no-slim') { o.noSlim = true; i -= 1; continue; }
    if (k === '--base') o.base = v;
    else if (k === '--routes') o.routes = v.split(',').map(s => s.trim()).filter(Boolean);
    else if (k === '--runs') o.runs = Math.max(1, Number(v) || 1);
    else if (k === '--mbps') o.mbps = Number(v) || 12;
    else if (k === '--latency') o.latency = Number(v) || 0;
    else if (k === '--out') o.out = v;
    else if (k === '--chrome') o.chrome = v;
    else throw new Error(`모르는 인자: ${k}`);
  }
  return o;
}

function freePort() {
  return new Promise((ok, fail) => {
    const s = createServer();
    s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => ok(port)); });
    s.on('error', fail);
  });
}

async function startServer() {
  const port = await freePort();
  const proc = spawn(process.execPath, [join(ROOT, 'tests/e2e/static_server.mjs'), join(ROOT, 'docs'), String(port)],
    { stdio: 'ignore', env: { ...process.env, STATIC_GZIP: '1' } });
  const base = `http://127.0.0.1:${port}/dashboard.html`;
  for (let i = 0; i < 50; i++) {
    await sleep(100);
    try { if ((await fetch(base)).ok) return { base, stop: () => proc.kill() }; } catch (_) { /* 아직 */ }
  }
  proc.kill();
  throw new Error('로컬 서버가 뜨지 않았습니다');
}

/** 경로 하나를 새로 열어 그려질 때까지 시간과 받은 양 */
async function measureOnce(cdp, base, route, transfers) {
  await cdp.send('Page.navigate', { url: 'about:blank' });
  await sleep(300);
  await cdp.send('Network.clearBrowserCache');
  transfers.length = 0;
  const t0 = Date.now();
  await cdp.send('Page.navigate', { url: `${base}#/${route}` });
  const ok = await waitUntil(cdp.ev, READY_EXPR, BOOT_LIMIT_MS);
  const ms = Date.now() - t0;
  const atReady = transfers.slice();
  await sleep(AFTER_READY_MS);
  return { ok, ms, atReady, all: transfers.slice(), errors: cdp.takeErrors() };
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const server = opts.base ? null : await startServer();
  const base = opts.base || server.base;
  const localHost = new URL(base).host;
  const profileDir = mkdtempSync(join(tmpdir(), 'gr-load-'));
  const cdp = await connectChrome(findChrome(opts.chrome), 0, profileDir);
  const urls = new Map();
  const transfers = [];
  cdp.on('Network.responseReceived', p => urls.set(p.requestId, p.response.url));
  cdp.on('Network.loadingFinished', p => transfers.push({ url: urls.get(p.requestId) || '', bytes: p.encodedDataLength }));
  const net = networkProfile(opts.mbps, opts.latency);
  const throttle = async (sid) => {
    await cdp.send('Network.enable', {}, sid);
    await cdp.send('Network.setCacheDisabled', { cacheDisabled: true }, sid);
    await cdp.send('Network.emulateNetworkConditions', net, sid);
  };
  // DuckDB 엔진(약 5MB wasm)은 워커가 받는다 — 워커에도 같은 망 조건을 걸고 받은 양을 센다
  cdp.on('Target.attachedToTarget', async (p) => {
    if (p.targetInfo.type === 'worker' || p.targetInfo.type === 'service_worker') await throttle(p.sessionId);
    await cdp.send('Runtime.runIfWaitingForDebugger', {}, p.sessionId);
  });
  await throttle();
  if (opts.noSlim) {                                        // meta.json 의 app_slim 을 지워 전체 파일을 받게
    cdp.on('Fetch.requestPaused', async (p) => {
      const meta = await (await fetch(p.request.url)).json();
      delete meta.app_slim;
      await cdp.send('Fetch.fulfillRequest', { requestId: p.requestId, responseCode: 200,
        body: Buffer.from(JSON.stringify(meta)).toString('base64'), responseHeaders: [{ name: 'Content-Type', value: 'application/json' }] });
    });
    await cdp.send('Fetch.enable', { patterns: [{ urlPattern: '*meta.json*' }] });
  }
  await cdp.send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  const results = [];
  try {
    for (const route of opts.routes) {
      const runs = [];
      for (let i = 0; i < opts.runs; i++) runs.push(await measureOnce(cdp, base, route, transfers));
      const ready = summarizeTransfers(runs.at(-1).atReady, { localHost, top: 6 });
      const all = summarizeTransfers(runs.at(-1).all, { localHost, top: 6 });
      const row = {
        route: decodeURIComponent(route), ok: runs.every(r => r.ok), ms: median(runs.map(r => r.ms)), runsMs: runs.map(r => r.ms),
        totalBytes: ready.totalBytes, localBytes: ready.localBytes, externalBytes: ready.externalBytes, requests: ready.requests,
        afterBytes: all.totalBytes - ready.totalBytes, top: ready.top, errors: runs.flatMap(r => r.errors).slice(0, 3),
      };
      results.push(row);
      console.log(`${row.ok ? '✓' : '✗'} ${row.route.padEnd(14)} ${String(row.ms).padStart(6)}ms (${row.runsMs.join('·')})`
        + `  받은 양 ${Math.round(row.totalBytes / KB)}KB (앱 ${Math.round(row.localBytes / KB)} · CDN ${Math.round(row.externalBytes / KB)}) 요청 ${row.requests}`
        + `  뒤에서 +${Math.round(row.afterBytes / KB)}KB`);
      console.log(`    큰 파일: ${row.top.map(t => `${t.name} ${Math.round(t.bytes / KB)}KB`).join(' · ')}`);
      if (row.errors.length) console.log(`    오류: ${row.errors.join(' | ')}`);
    }
  } finally {
    await cdp.close();
    removeProfile(profileDir);
    server?.stop();
  }
  const meta = { base: opts.base ? base : 'local(gzip)', slim: !opts.noSlim, mbps: opts.mbps, latency: opts.latency, runs: opts.runs, at: new Date().toISOString() };
  if (opts.out) writeFileSync(opts.out, JSON.stringify({ meta, results }, null, 2));
  process.exitCode = results.every(r => r.ok) ? 0 : 1;
}

main().catch(err => { console.error(err.message || err); process.exitCode = 2; });
