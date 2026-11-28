// 검수 흐름 리허설 (2026-11-29) — 앱 #/review '오늘 먼저 볼' 줄을 실제로 누르고 '결과 복사' 글을 받아 파일로 쓴다.
//   node tests/e2e/review_rehearsal.mjs --base http://127.0.0.1:8792/dashboard.html --out /tmp/x/pasted.txt [--chrome <경로>] [--debug-port 0]
// 누르는 규칙(줄 번호 기준, 다시 돌려도 같음): 4의 배수째 = 틀림+메모(쉼표·따옴표 포함) · 4로 나눠 3 남는 줄 = 모름 · 나머지 = 맞음.
// 그 뒤는 scripts/review_rehearsal.sh 가 잇는다: 받은 글 → scripts/apply_review.py --paste --out-dir <임시 폴더> → 결과 검사.
// 브라우저 저장소는 임시 크롬 프로필이라 사용자의 실제 검수 기록과 섞이지 않는다.
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { BOOT_LIMIT_MS, READY_EXPR, connectChrome, findChrome, removeProfile, sleep, waitUntil } from './cdp.mjs';

export const MEMO = '재즈, "퓨전" 쪽 — 2019 데뷔';

/** 줄 번호(0부터) → 누를 판정 */
export function verdictFor(i) {
  if (i % 4 === 0) return 'wrong';
  if (i % 4 === 3) return 'unsure';
  return 'right';
}

function parseArgs(argv) {
  const opts = { base: '', out: '', chrome: '', debugPort: 0 };
  for (let i = 0; i < argv.length; i += 2) {
    const [k, v] = [argv[i], argv[i + 1]];
    if (k === '--base') opts.base = v;
    else if (k === '--out') opts.out = v;
    else if (k === '--chrome') opts.chrome = v;
    else if (k === '--debug-port') opts.debugPort = Number(v);
    else throw new Error(`모르는 인자: ${k}`);
  }
  if (!opts.base || !opts.out) throw new Error('--base <앱 주소> 와 --out <받은 글을 쓸 파일> 이 필요합니다');
  return opts;
}

const ROWS = '#rvToday tbody tr';

async function run(opts) {
  const profileDir = mkdtempSync(join(tmpdir(), 'review-rehearsal-'));
  let cdp = null;
  try {
    cdp = await connectChrome(findChrome(opts.chrome), opts.debugPort, profileDir);
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
    await cdp.send('Page.navigate', { url: `${opts.base}#/home` });
    if (!await waitUntil(cdp.ev, READY_EXPR, BOOT_LIMIT_MS)) throw new Error('앱이 뜨지 않았습니다');
    // '결과 복사'가 쓰는 글을 가로채 둔다 (헤드리스에서는 실제 클립보드를 못 읽음)
    await cdp.ev(`(() => { window.__copied = null;
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: (t) => { window.__copied = t; return Promise.resolve(); } } }); })()`);
    await cdp.ev(`(() => { location.hash = '#/review'; })()`);
    if (!await waitUntil(cdp.ev, `document.querySelectorAll('${ROWS}').length > 0`, 20000)) throw new Error("'오늘 먼저 볼' 묶음이 없습니다");
    await sleep(300);
    const total = await cdp.ev(`document.querySelectorAll('${ROWS}').length`);
    const pressed = { right: 0, wrong: 0, unsure: 0 };
    for (let i = 0; i < total; i++) {
      const verdict = verdictFor(i);
      // 누르면 화면을 다시 그리므로 줄을 매번 번호로 다시 찾는다
      const ok = await cdp.ev(`(() => { const b = document.querySelectorAll('${ROWS}')[${i}]?.querySelector('[data-rv-verdict="${verdict}"]'); if (!b) return false; b.click(); return true; })()`);
      if (!ok) throw new Error(`${i + 1}번째 줄에 ${verdict} 단추가 없습니다`);
      pressed[verdict] += 1;
      if (verdict === 'wrong') {
        await cdp.ev(`(() => { const m = document.querySelectorAll('${ROWS}')[${i}].querySelector('[data-rv-memo]'); m.value = ${JSON.stringify(MEMO)}; m.dispatchEvent(new Event('change', { bubbles: true })); })()`);
      }
      await sleep(40);
    }
    const head = await cdp.ev(`document.querySelector('#rvToday .block-meta')?.textContent || ''`);
    await cdp.ev(`(() => { document.getElementById('rvCopy').click(); })()`);
    if (!await waitUntil(cdp.ev, 'typeof window.__copied === "string"', 5000)) throw new Error("'결과 복사'가 글을 만들지 않았습니다");
    const copied = await cdp.ev('window.__copied');
    // 채팅에 붙일 때 생기는 것들을 일부러 섞는다: 앞뒤 말, 코드 울타리, CRLF
    writeFileSync(opts.out, `검수 결과 붙여요\r\n\`\`\`\r\n${copied.replace(/\n/g, '\r\n')}\`\`\`\r\n`, 'utf8');
    const errors = cdp.takeErrors();
    return { total, pressed, head, lines: copied.trim().split('\n').length - 1, errors };
  } finally {
    if (cdp) await cdp.close();
    removeProfile(profileDir);
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  try {
    const result = await run(parseArgs(process.argv.slice(2)));
    console.log(JSON.stringify(result));
    process.exit(result.errors.length ? 1 : 0);
  } catch (e) {
    console.error(`리허설 실패: ${e.message}`);
    process.exit(1);
  }
}
