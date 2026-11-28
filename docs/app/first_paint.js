/**
 * 첫 화면 먼저 그리기 (2026-11-29) — 홈·발굴 기본 화면을 DB 엔진(DuckDB 약 5MB)·전체 CSV 를 받기 전에 보여 준다.
 * 화면은 매일 scripts/first_paint.py(→ scripts/first_paint.mjs)가 진짜 앱을 헤드리스 크롬으로 열어 그대로 떠 둔 것
 * (lab/data/first_paint.json, 압축 약 20KB). 같은 코드로 그린 화면이라 숫자가 같다.
 * 엔진이 준비되면 app.js 가 같은 화면을 다시 그려 조용히 갈아 끼우고(verifyFirstPaint), 미리 만든 화면과 숫자(서명)가
 * 다르면 엔진 값이 남고 콘솔에 경고한다. 이 파일은 db.js 를 부르지 않는다 — dashboard.html 에서 app.js 보다 먼저 따로 실행.
 * 순수 함수는 tests/js/first_paint.test.mjs.
 */

export const FP_VERSION = 1;
const FP_URL = 'lab/data/first_paint.json';
const META_URL = 'lab/data/meta.json';
const ROWS_CHECKED = 20;   // 발굴 첫 화면 줄 수 (candidates.js visibleCount)
const STYLE_ID = 'firstPaintStyle';

/** 먼저 그릴 수 있는 주소: 조건 없는 홈·발굴만. 아니면 null */
export function routeForHash(hash) {
  const h = String(hash || '');
  if (h.includes('?')) return null;
  const path = h.replace(/^#\/?/, '');
  if (path === '' || path === 'home') return 'home';
  if (path === 'discover') return 'discover';
  return null;
}

/** 미리 만든 화면을 믿어도 되나 — 지금 랩 데이터(generated_at·data_end)로 만든 것이고 그 화면이 있을 때만 */
export function fpUsable(fp, meta, route) {
  if (!fp || !meta || fp.version !== FP_VERSION) return false;
  if (!meta.generated_at || fp.generated_at !== meta.generated_at || fp.data_end !== meta.data_end) return false;
  const screen = fp.screens?.[route];
  return Boolean(screen && typeof screen.html === 'string' && screen.html.length > 0);
}

/** meta.json 보조 파일 목록에 있나 — 없으면 받지 않는다(없는 파일 404 가 콘솔 오류로 남지 않게, update_meta_extras.py) */
export function fpListed(meta) {
  return Array.isArray(meta?.extras) && meta.extras.includes('first_paint');
}

export function normText(s) {
  return String(s ?? '').replace(/\s+/g, ' ').trim();
}

/**
 * 화면의 숫자 서명 — 미리 만든 화면과 엔진이 다시 그린 화면을 맞춰 볼 때. 담기·듣기 단추 글자처럼 사람마다 다른 칸은 뺀다.
 * @param {{querySelectorAll: Function}} root
 * @param {'home'|'discover'} route
 */
export function fpSignature(root, route) {
  const texts = sel => [...root.querySelectorAll(sel)].map(e => normText(e.textContent));
  if (route === 'home') {
    return {
      brief: texts('.home-brief .hb-text'),
      picks: [...root.querySelectorAll('.ux-weekly-picks .home-chart-row')].map(r => (
        `${r.querySelector('a.home-chart-team')?.getAttribute('href') || ''}|${normText(r.querySelector('.home-chart-metric')?.textContent)}`)),
    };
  }
  if (route === 'discover') {
    return {
      presets: texts('.disc-preset-cnt'),
      rows: [...root.querySelectorAll('#candTbody tr[data-team-key]')].slice(0, ROWS_CHECKED).map(r => (
        `${r.getAttribute('data-team-key')}|${normText(r.querySelector('.cand-rank-col')?.textContent)}|${normText(r.querySelector('.cand-score-col')?.textContent)}`)),
    };
  }
  return {};
}

/** 미리 만든 서명과 다른 칸 이름 */
export function diffSignatures(expected, actual) {
  if (!expected) return [];
  return Object.keys(expected).filter(k => JSON.stringify(expected[k]) !== JSON.stringify(actual?.[k]));
}

// ---------- 브라우저 ----------

let shown = null;   // { route, signature, skeleton } — 미리 만든 화면을 보여 주는 중
let lastCheck = null;   // 마지막 맞춰 보기 결과 { route, diff } (점검 도구용)

/** 마지막으로 미리 만든 화면과 엔진 화면을 맞춰 본 결과 — 없으면 null (tests/e2e/first_paint_check.mjs) */
export function lastFirstPaintCheck() {
  return lastCheck;
}

/** 지금 그려진 화면을 떠 감 (scripts/first_paint.mjs 가 부름) */
export function captureScreen(route) {
  const root = document.getElementById('viewRoot');
  return { html: root.innerHTML, signature: fpSignature(root, route) };
}

async function getJson(url, cache) {
  const r = await fetch(url, { cache });
  return r.ok ? r.json() : null;
}

function injectStyle() {
  if (document.getElementById(STYLE_ID)) return;
  const st = document.createElement('style');
  st.id = STYLE_ID;
  // 엔진이 준비되기 전엔 단추·입력이 아직 안 움직인다 — 눌러도 아무 일 없게 (링크는 됨)
  st.textContent = '#viewRoot.is-first-paint button,#viewRoot.is-first-paint select,#viewRoot.is-first-paint input'
    + '{pointer-events:none}#viewRoot.is-first-paint{cursor:progress}';
  document.head.append(st);
}

function clearMarks(root) {
  if (root.dataset.skelPending === 'first-paint') delete root.dataset.skelPending;
  root.classList.remove('is-first-paint');
  root.removeAttribute('aria-busy');
  window.removeEventListener('hashchange', onHashBeforeReady);
}

/** 엔진 전에 다른 화면으로 가면 미리 만든 화면을 거두고 원래 뼈대로 */
function onHashBeforeReady() {
  const root = document.getElementById('viewRoot');
  if (!shown || !root || routeForHash(location.hash) === shown.route) return;
  if (root.classList.contains('is-first-paint')) root.innerHTML = shown.skeleton;
  clearMarks(root);
  shown = null;
}

/** 조건 없는 홈·발굴이고 앱이 아직 안 그렸으면 미리 만든 화면을 넣는다. 넣었으면 true */
export async function showFirstPaint() {
  const route = routeForHash(location.hash);
  const root = document.getElementById('viewRoot');
  if (!route || !root || !root.querySelector('.skeleton-wrap')) return false;
  let meta;
  let fp;
  try {
    meta = await getJson(META_URL, 'no-store');
    if (!fpListed(meta)) return false;
    fp = await getJson(FP_URL, 'no-cache');
  } catch (_) {
    return false;   // 못 읽으면 예전처럼 엔진을 기다림
  }
  if (!fpUsable(fp, meta, route)) return false;
  if (routeForHash(location.hash) !== route || !root.querySelector('.skeleton-wrap')) return false;   // 그 사이 앱이 그렸거나 주소가 바뀜
  shown = { route, signature: fp.screens[route].signature || null, skeleton: root.innerHTML };
  injectStyle();
  root.innerHTML = fp.screens[route].html;
  root.classList.add('is-first-paint');
  root.setAttribute('aria-busy', 'true');
  root.dataset.skelPending = 'first-paint';   // 점검 도구(READY)가 진짜 화면 전엔 '다 그림'으로 보지 않게 — app.js 가 지움
  document.getElementById('topStatus')?.classList.add('busy');
  window.addEventListener('hashchange', onHashBeforeReady);
  return true;
}

/** 미리 만든 화면을 보여 주는 중인가 (app.js 가 뼈대로 덮지 않게) */
export function isFirstPaintShown() {
  return Boolean(shown);
}

/**
 * 엔진으로 진짜 화면을 그린 뒤 app.js 가 부름 — 미리 만든 화면과 숫자가 다르면 콘솔 경고(화면은 이미 엔진 값).
 * @returns {string[]} 다른 칸 이름
 */
export function verifyFirstPaint(root) {
  if (!shown || !root) return [];
  const exp = shown;
  shown = null;
  clearMarks(root);
  if (routeForHash(location.hash) !== exp.route) return [];
  const diff = diffSignatures(exp.signature, fpSignature(root, exp.route));
  lastCheck = { route: exp.route, diff };
  if (diff.length) console.warn(`첫 화면 미리 계산과 엔진 결과가 달라 엔진 값으로 바꿨습니다 (${exp.route}: ${diff.join(', ')})`);
  return diff;
}

if (typeof document !== 'undefined' && typeof window !== 'undefined') {
  showFirstPaint().catch(() => false);
}
