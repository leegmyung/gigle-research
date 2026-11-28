// 앱 홈·발굴 첫 화면 뜨기 — scripts/first_paint.py 가 부른다 (직접: node scripts/first_paint.mjs --out 파일.json).
// docs/ 를 로컬 서버로 띄우고 헤드리스 크롬으로 #/home·#/discover 를 빈 저장소로 열어, 다 그려지면(cdp.mjs READY)
// #viewRoot 를 떠 간다(docs/app/first_paint.js captureScreen). 콘솔 오류가 있으면 실패(코드 1) — 깨진 화면을 떠 두지 않게.
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { BOOT_LIMIT_MS, READY_EXPR, connectChrome, findChrome, removeProfile, sleep, waitUntil } from '../tests/e2e/cdp.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SCREENS = ['home', 'discover'];
const SETTLE_MS = 1500;   // 다 그린 뒤 뒤늦게 채우는 칸(사진·별점 등)을 기다림
const VERSION = 1;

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

async function captureAll(cdp, base) {
  const origin = new URL(base).origin;
  const screens = {};
  for (const route of SCREENS) {
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await cdp.send('Storage.clearDataForOrigin', { origin, storageTypes: 'local_storage,indexeddb,cache_storage' });
    await sleep(200);
    cdp.takeErrors();
    await cdp.send('Page.navigate', { url: `${base}#/${route}` });
    if (!(await waitUntil(cdp.ev, READY_EXPR, BOOT_LIMIT_MS))) {
      const state = await cdp.ev(`JSON.stringify({ status: document.getElementById('topStatus')?.textContent, skel: document.getElementById('viewRoot')?.dataset.skelPending, text: (document.getElementById('viewRoot')?.innerText || '').slice(0, 40) })`);
      throw new Error(`${route}: 제한 시간 안에 안 그려짐 ${state} ${cdp.takeErrors().slice(0, 2).join(' | ')}`);
    }
    await sleep(SETTLE_MS);
    const errors = cdp.takeErrors();
    if (errors.length) throw new Error(`${route}: 콘솔 오류 ${errors.slice(0, 2).join(' | ')}`);
    screens[route] = JSON.parse(await cdp.ev(`import('./app/first_paint.js').then(m => JSON.stringify(m.captureScreen('${route}')))`));
  }
  return screens;
}

async function main() {
  const i = process.argv.indexOf('--out');
  if (i < 0 || !process.argv[i + 1]) throw new Error('--out <파일> 이 필요합니다');
  const meta = JSON.parse(readFileSync(join(ROOT, 'docs/lab/data/meta.json'), 'utf8'));
  const server = await startServer();
  const profileDir = mkdtempSync(join(tmpdir(), 'gr-fp-'));
  const cdp = await connectChrome(findChrome(process.env.CHROME_PATH || ''), 0, profileDir);
  try {
    await cdp.send('Network.enable');
    await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
    const screens = await captureAll(cdp, server.base);
    writeFileSync(process.argv[i + 1], JSON.stringify({
      version: VERSION, generated_at: meta.generated_at, data_end: meta.data_end, extras_updated_at: meta.extras_updated_at || '',
      made_at: new Date().toISOString(), screens,
    }));
  } finally {
    await cdp.close();
    removeProfile(profileDir);
    server.stop();
  }
}

main().catch((err) => { console.error(`❌ ${err.message || err}`); process.exitCode = 1; });
