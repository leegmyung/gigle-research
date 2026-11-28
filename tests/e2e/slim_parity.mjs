// 날씬한 파일 점검 (수동 실행) — 첫 화면을 core(lab/data/app/*_core.csv)만으로 그려도 전체 파일과 숫자가 같은지.
//   node tests/e2e/slim_parity.mjs [--out 결과.json]
// 두 번 연다: ① 전체 — meta.json 의 app_slim 을 지워서 예전처럼 전체 파일을 받게 ② core 만 — *_rest.csv 를 막아서 나머지를 못 받게.
// 비교: 후보 상위 300(키·점수), 발굴 단계별 팀(백지 포함), 떠오르는 팀, 갓 데뷔, 다가올 공연 수, 이번 주 새 신호, 장르 순서,
//       그리고 홈·발굴·차트·공연장·도시·공연장 상세·알림 화면 글자(시각 같은 바뀌는 글자는 뺌). 하나라도 다르면 종료 코드 1.
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { BOOT_LIMIT_MS, READY_EXPR, connectChrome, findChrome, removeProfile, sleep, waitUntil } from './cdp.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const SETTLE_MS = 1200;
// 나머지(rest)를 받은 뒤 그리는 화면 — 전체 모드와 '날씬한+rest' 모드를 비교
const FULL_SCREENS = [`team/${encodeURIComponent('포져군단')}`, `team/${encodeURIComponent('포져군단')}/events`, 'verify/scorecard',
  `search?q=${encodeURIComponent('포')}`, 'mine'];
const SCREENS = ['home', 'discover', 'charts', 'charts/debut', 'venues', 'venues/list', 'cities',
  `venue/${encodeURIComponent('Club FF')}`, 'alerts'];

// 페이지 안에서 앱 질의를 직접 불러 결과를 짧게 요약 (같으면 같은 글자)
const QUERY_EXPR = `(async () => {
  const db = await import('./app/db.js');
  const { appState } = await import('./app/state.js');
  const out = {};
  const safe = async (k, f) => { try { out[k] = await f(); } catch (e) { out[k] = 'ERR ' + (e.message || e); } };
  await safe('candidates_top300', async () => (await db.queryCandidates({ limit: 300 })).map(r => r.team_key + ':' + Number(r.score).toFixed(4)));
  await safe('stages', async () => { const s = await db.queryDiscoveryStages({}); const by = {};
    for (const r of s.rows) (by[r.stage] = by[r.stage] || []).push(r.team_key); return Object.fromEntries(Object.entries(by).map(([k, v]) => [k, v.sort()])); });
  await safe('rising', async () => (await db.queryRisingPreset({})).map(r => r.team_key));
  await safe('debut', async () => { const d = await db.queryDebutCandidates({}); return { total: d.total, m: d.mentioned.map(r => r.team_key).sort(), u: d.unmentioned.map(r => r.team_key).sort() }; });   // 같은 값끼리 순서는 DuckDB 마다 달라 집합으로 (화면 글자는 아래에서 따로 비교)
  await safe('upcoming', async () => (await db.queryUpcomingGigs({ asOf: appState.cfg.as_of })).length);
  await safe('weekly', async () => { const w = await db.queryWeeklyDigestExtras([], { videos: false }); return { total: w.signalStats.total, by: w.signalStats.byBranch }; });
  out.genres = appState.validGenres;
  out.fullLoaded = appState.fullDataLoaded;
  return JSON.stringify(out);
})()`;

const TEXT_EXPR = `(() => (document.getElementById('viewRoot')?.innerText || '')
  .replace(/\\d+(\\.\\d+)?\\s*(ms|초)\\b/g, '#').replace(/\\d{1,2}:\\d{2}/g, '#'))()`;

function freePort() {
  return new Promise((ok, fail) => {
    const s = createServer();
    s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => ok(port)); });
    s.on('error', fail);
  });
}

async function startServer() {
  const port = await freePort();
  const proc = spawn(process.execPath, [join(ROOT, 'tests/e2e/static_server.mjs'), join(ROOT, 'docs'), String(port)], { stdio: 'ignore' });
  const base = `http://127.0.0.1:${port}/dashboard.html`;
  for (let i = 0; i < 50; i++) {
    await sleep(100);
    try { if ((await fetch(base)).ok) return { base, stop: () => proc.kill() }; } catch (_) { /* 아직 */ }
  }
  proc.kill();
  throw new Error('로컬 서버가 뜨지 않았습니다');
}

/** mode: 'full' (app_slim 지움) | 'core' (*_rest.csv 막음) */
async function capture(cdp, base, mode, screens = SCREENS) {
  await cdp.send('Fetch.enable', { patterns: [{ urlPattern: '*meta.json*' }, { urlPattern: '*_rest.csv*' }] });
  const out = { queries: null, screens: {} };
  for (const route of ['home', ...screens]) {
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await cdp.send('Storage.clearDataForOrigin', { origin: new URL(base).origin, storageTypes: 'local_storage,indexeddb,cache_storage' });
    await sleep(200);
    await cdp.send('Page.navigate', { url: `${base}#/${route}` });
    const ok = await waitUntil(cdp.ev, READY_EXPR, BOOT_LIMIT_MS);
    await sleep(SETTLE_MS);
    if (!out.queries) { out.queries = JSON.parse(await cdp.ev(QUERY_EXPR)); continue; }
    out.screens[decodeURIComponent(route)] = ok ? await cdp.ev(TEXT_EXPR) : '(안 그려짐)';
  }
  await cdp.send('Fetch.disable');
  return out;
}

function diffKeys(a, b) {
  const keys = [...new Set([...Object.keys(a), ...Object.keys(b)])];
  return keys.filter(k => JSON.stringify(a[k]) !== JSON.stringify(b[k]));
}

async function main() {
  const outArg = process.argv.indexOf('--out');
  const server = await startServer();
  const profileDir = mkdtempSync(join(tmpdir(), 'gr-slim-'));
  const cdp = await connectChrome(findChrome(''), 0, profileDir);
  let mode = 'full';
  cdp.on('Fetch.requestPaused', async (p) => {
    const url = p.request.url;
    if (url.includes('_rest.csv')) {
      if (mode === 'core') { await cdp.send('Fetch.fulfillRequest', { requestId: p.requestId, responseCode: 404, body: '' }); return; }
      await cdp.send('Fetch.continueRequest', { requestId: p.requestId });
      return;
    }
    if (mode === 'full') {                                  // meta.json 에서 app_slim 을 지움 → 전체 파일
      const r = await fetch(url);
      const meta = await r.json();
      delete meta.app_slim;
      const body = Buffer.from(JSON.stringify(meta)).toString('base64');
      await cdp.send('Fetch.fulfillRequest', { requestId: p.requestId, responseCode: 200, body,
        responseHeaders: [{ name: 'Content-Type', value: 'application/json' }] });
      return;
    }
    await cdp.send('Fetch.continueRequest', { requestId: p.requestId });
  });
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  let full;
  let core;
  let fullRest;
  let slimRest;
  try {
    full = await capture(cdp, server.base, 'full');
    fullRest = await capture(cdp, server.base, 'full', FULL_SCREENS);
    mode = 'slim';                                           // 아무것도 안 막음 — rest 를 받은 뒤 그리는 화면
    slimRest = await capture(cdp, server.base, 'slim', FULL_SCREENS);
    mode = 'core';
    core = await capture(cdp, server.base, 'core');
  } finally {
    await cdp.close();
    removeProfile(profileDir);
    server.stop();
  }
  const qDiff = diffKeys(full.queries, core.queries).filter(k => k !== 'fullLoaded');
  const sDiff = [...diffKeys(full.screens, core.screens), ...diffKeys(fullRest.screens, slimRest.screens)];
  Object.assign(full.screens, fullRest.screens);
  console.log(`전체 모드 fullLoaded=${full.queries.fullLoaded} · core 모드 fullLoaded=${core.queries.fullLoaded} (false 여야 core 만으로 잰 것)`);
  console.log(`후보 상위 ${full.queries.candidates_top300.length} · 단계 ${Object.entries(full.queries.stages).map(([k, v]) => `${k}:${v.length}`).join(' ')}`
    + ` · 떠오르는 ${full.queries.rising.length} · 갓 데뷔 ${full.queries.debut.total} · 다가올 공연 ${full.queries.upcoming} · 이번 주 신호 ${full.queries.weekly.total}`);
  for (const k of Object.keys(full.queries)) if (k !== 'fullLoaded') console.log(`${qDiff.includes(k) ? '✗' : '✓'} 질의 ${k}`);
  for (const k of Object.keys(full.screens)) console.log(`${sDiff.includes(k) ? '✗' : '✓'} 화면 ${k} (${full.screens[k].length}자)`);
  if (outArg > 0) writeFileSync(process.argv[outArg + 1], JSON.stringify({ full, core, slimRest, qDiff, sDiff }, null, 1));
  process.exitCode = (qDiff.length || sDiff.length || core.queries.fullLoaded) ? 1 : 0;
}

main().catch(err => { console.error(err.message || err); process.exitCode = 2; });
