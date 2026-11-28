// 첫 화면 먼저 그리기 점검 (수동 실행) — node tests/e2e/first_paint_check.mjs
// 느린 망(12Mbps, DB 엔진 워커 포함)에서 홈·발굴을 열어:
//   ① 미리 만든 화면(app/first_paint.js)이 엔진보다 먼저 뜨는지 ② 갈아 끼우기 전에 뼈대(불러오는 중)로 깜빡이지 않는지
//   ③ 엔진으로 다시 그린 화면의 숫자 서명이 미리 만든 것과 같고 콘솔 경고·오류가 없는지
//   ④ 일부러 틀린 미리 만든 화면을 주면 엔진 값이 남고 콘솔 경고가 나는지
//   ⑤ 이미 담은 사람(내 목록에 팀·공연장·필터): 미리 만든 화면에서 바로 '담음'·처음 시작하기 카드 없음 — 엔진 화면과 같게.
// 하나라도 어기면 종료 코드 1.
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { BOOT_LIMIT_MS, READY_EXPR, connectChrome, findChrome, removeProfile, sleep } from './cdp.mjs';
import { networkProfile } from './load_rules.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const POLL_MS = 50;
const STATE_EXPR = `(() => { const r = document.getElementById('viewRoot');
  return JSON.stringify({ fp: r.classList.contains('is-first-paint'), skel: Boolean(r.querySelector('.skeleton-wrap:not([data-fp-shell])')) }); })()`;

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

// 담은 팀 단추가 눌린 수 · 처음 시작하기 카드가 있나
const personalExpr = key => `JSON.stringify({ pressed: document.querySelectorAll('#viewRoot [data-watch-key="${key}"][aria-pressed="true"]').length,
  onboard: Boolean(document.getElementById('todayOnboardStrip')) })`;

async function openOnce(cdp, base, route, warnings, mine = null) {
  const watchKey = mine?.teams?.[0]?.team_key || '';
  const pre = mine ? (await cdp.send('Page.addScriptToEvaluateOnNewDocument', {
    source: `try { if (location.protocol.startsWith('http')) localStorage.setItem('cd_mine_v1', ${JSON.stringify(JSON.stringify(mine))}); } catch (_) {}`,
  })).result?.identifier : null;
  await cdp.send('Page.navigate', { url: 'about:blank' });
  await cdp.send('Storage.clearDataForOrigin', { origin: new URL(base).origin, storageTypes: 'local_storage,indexeddb,cache_storage' });
  await cdp.send('Network.clearBrowserCache');
  await sleep(200);
  cdp.takeErrors();
  warnings.length = 0;
  const t0 = Date.now();
  await cdp.send('Page.navigate', { url: `${base}#/${route}` });
  let fpAt = null;
  let flash = false;
  let ready = false;
  let fpPersonal = null;
  while (Date.now() - t0 < BOOT_LIMIT_MS) {
    await sleep(POLL_MS);
    const st = JSON.parse(await cdp.ev(STATE_EXPR));
    if (st.fp && fpAt === null) {
      fpAt = Date.now() - t0;
      if (mine) fpPersonal = JSON.parse(await cdp.ev(personalExpr(watchKey)));
    }
    if (fpAt !== null && st.skel) flash = true;
    if (await cdp.ev(READY_EXPR)) { ready = true; break; }
  }
  const readyAt = Date.now() - t0;
  await sleep(800);
  const check = JSON.parse(await cdp.ev(`import('./app/first_paint.js').then(m => JSON.stringify(m.lastFirstPaintCheck()))`));
  const enginePersonal = mine ? JSON.parse(await cdp.ev(personalExpr(watchKey))) : null;
  if (pre) await cdp.send('Page.removeScriptToEvaluateOnNewDocument', { identifier: pre });
  return { ready, fpAt, readyAt, flash, check, fpPersonal, enginePersonal, errors: cdp.takeErrors(), warnings: warnings.slice() };
}

async function main() {
  const server = await startServer();
  const profileDir = mkdtempSync(join(tmpdir(), 'gr-fpc-'));
  const cdp = await connectChrome(findChrome(process.env.CHROME_PATH || ''), 0, profileDir);
  const warnings = [];
  let tamper = false;
  cdp.on('Runtime.consoleAPICalled', (p) => { if (p.type === 'warning') warnings.push(p.args.map(a => a.value ?? '').join(' ')); });
  cdp.on('Fetch.requestPaused', async (p) => {                // ④: 미리 만든 화면의 숫자를 일부러 틀리게
    const fp = await (await fetch(p.request.url)).json();
    for (const sc of Object.values(fp.screens || {})) {
      const k = Object.keys(sc.signature || {})[0];
      if (k && sc.signature[k].length) sc.signature[k] = ['틀린 값', ...sc.signature[k].slice(1)];
    }
    await cdp.send('Fetch.fulfillRequest', { requestId: p.requestId, responseCode: 200,
      body: Buffer.from(JSON.stringify(fp)).toString('base64'), responseHeaders: [{ name: 'Content-Type', value: 'application/json' }] });
  });
  const net = networkProfile(12, 40);
  const throttle = async (sid) => {
    await cdp.send('Network.enable', {}, sid);
    await cdp.send('Network.setCacheDisabled', { cacheDisabled: true }, sid);
    await cdp.send('Network.emulateNetworkConditions', net, sid);
  };
  cdp.on('Target.attachedToTarget', async (p) => {
    if (p.targetInfo.type === 'worker') await throttle(p.sessionId);
    await cdp.send('Runtime.runIfWaitingForDebugger', {}, p.sessionId);
  });
  await throttle();
  await cdp.send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  const problems = [];
  try {
    for (const route of ['home', 'discover']) {
      const r = await openOnce(cdp, server.base, route, warnings);
      console.log(`${route}: 미리 만든 화면 ${r.fpAt ?? '안 뜸'}ms → 엔진 화면 ${r.readyAt}ms · 깜빡임 ${r.flash ? '있음' : '없음'}`
        + ` · 맞춰 보기 ${JSON.stringify(r.check)} · 경고 ${r.warnings.length} · 오류 ${r.errors.length}`);
      if (!r.ready) problems.push(`${route}: 엔진 화면이 안 그려짐`);
      if (r.fpAt === null) problems.push(`${route}: 미리 만든 화면이 안 뜸`);
      if (r.flash) problems.push(`${route}: 뼈대로 깜빡임`);
      if (!r.check || r.check.route !== route || r.check.diff.length) problems.push(`${route}: 숫자 서명 다름 ${JSON.stringify(r.check)}`);
      if (r.warnings.length || r.errors.length) problems.push(`${route}: 경고·오류 ${[...r.warnings, ...r.errors].slice(0, 2).join(' | ')}`);
    }
    // ⑥ 팀·공연장: 주소만으로 머리·탭 뼈대가 먼저 (맞춰 볼 숫자는 없음)
    for (const route of [`team/${encodeURIComponent('포져군단')}`, `venue/${encodeURIComponent('Club FF')}/flow`]) {
      const r = await openOnce(cdp, server.base, route, warnings);
      const label = decodeURIComponent(route);
      console.log(`${label}: 뼈대 ${r.fpAt ?? '안 뜸'}ms → 엔진 화면 ${r.readyAt}ms · 깜빡임 ${r.flash ? '있음' : '없음'} · 경고 ${r.warnings.length} · 오류 ${r.errors.length}`);
      if (!r.ready) problems.push(`${label}: 엔진 화면이 안 그려짐`);
      if (r.fpAt === null || r.fpAt > 1500) problems.push(`${label}: 뼈대가 늦거나 안 뜸 (${r.fpAt})`);
      if (r.flash) problems.push(`${label}: 일반 뼈대로 깜빡임`);
      if (r.warnings.length || r.errors.length) problems.push(`${label}: 경고·오류 ${[...r.warnings, ...r.errors].slice(0, 2).join(' | ')}`);
    }
    // ⑤ 이미 담은 사람 — 홈 '볼 신인' 첫 팀을 담아 둠
    const fpFile = JSON.parse(readFileSync(join(ROOT, 'docs/lab/data/first_paint.json'), 'utf8'));
    const firstPick = decodeURIComponent(String(fpFile.screens.home.signature.picks[0] || '').split('|')[0].replace('#/team/', ''));
    const mine = { v: 1, teams: [{ team_key: firstPick, display_name: firstPick, added_at: '2026-11-29', status: 'watching' }],
      venues: ['Club FF'], filters: [{ id: 'f1', name: '시험', hash: '#/discover', spec: {} }] };
    const m = await openOnce(cdp, server.base, 'home', warnings, mine);
    console.log(`담은 사람(${firstPick}): 미리 만든 화면 ${JSON.stringify(m.fpPersonal)} · 엔진 화면 ${JSON.stringify(m.enginePersonal)} · 맞춰 보기 ${JSON.stringify(m.check)}`);
    if (!m.fpPersonal || m.fpPersonal.pressed < 1 || m.fpPersonal.onboard) problems.push(`담은 사람: 미리 만든 화면에 반영 안 됨 ${JSON.stringify(m.fpPersonal)}`);
    if (JSON.stringify(m.fpPersonal) !== JSON.stringify(m.enginePersonal)) problems.push(`담은 사람: 미리 만든 화면과 엔진 화면이 다름`);
    if (m.check?.diff?.length || m.warnings.length || m.errors.length) problems.push(`담은 사람: 서명·경고·오류 ${JSON.stringify(m.check)} ${m.warnings[0] || ''}`);
    tamper = true;
    await cdp.send('Fetch.enable', { patterns: [{ urlPattern: '*first_paint.json*' }] });
    const t = await openOnce(cdp, server.base, 'home', warnings);
    console.log(`틀린 미리 만든 화면: 맞춰 보기 ${JSON.stringify(t.check)} · 경고 ${t.warnings.length}`);
    if (!t.check?.diff?.length || !t.warnings.some(w => w.includes('엔진 값'))) problems.push('틀린 미리 만든 화면을 못 알아챔');
  } finally {
    if (tamper) await cdp.send('Fetch.disable').catch(() => null);
    await cdp.close();
    removeProfile(profileDir);
    server.stop();
  }
  for (const p of problems) console.log(`✗ ${p}`);
  console.log(problems.length ? `문제 ${problems.length}건` : '✓ 첫 화면 먼저 그리기 정상');
  process.exitCode = problems.length ? 1 : 0;
}

main().catch((err) => { console.error(err.message || err); process.exitCode = 2; });
