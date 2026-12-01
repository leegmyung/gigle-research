/**
 * 첫 화면 먼저 그리기 (2026-11-29) — 홈·발굴 기본 화면을 DB 엔진(DuckDB 약 5MB)·전체 CSV 를 받기 전에 보여 준다.
 * 화면은 매일 scripts/first_paint.py(→ scripts/first_paint.mjs)가 진짜 앱을 헤드리스 크롬으로 열어 그대로 떠 둔 것
 * (lab/data/first_paint.json, 압축 약 20KB). 같은 코드로 그린 화면이라 숫자가 같다.
 * 엔진이 준비되면 app.js 가 같은 화면을 다시 그려 조용히 갈아 끼우고(verifyFirstPaint), 미리 만든 화면과 숫자(서명)가
 * 다르면 엔진 값이 남고 콘솔에 경고한다. 이 파일은 db.js 를 부르지 않는다 — dashboard.html 에서 app.js 보다 먼저 따로 실행.
 * 순수 함수는 tests/js/first_paint.test.mjs.
 */

import { readMineSection } from './mine_store.js';
import { WATCH_LABELS } from './watch_labels.js';
import { TEAM_TAB_LABELS, VENUE_TAB_LABELS } from './tab_labels.js';

export const FP_VERSION = 1;
const FP_URL = 'lab/data/first_paint.json';
const META_URL = 'lab/data/meta.json';
const ROWS_CHECKED = 20;   // 팀 목록 첫 화면 줄 수 (candidates.js visibleCount)
const STYLE_ID = 'firstPaintStyle';

/** 먼저 그릴 수 있는 주소: 조건 없는 홈·팀 목록(#/teams, 옛 #/discover)만. 아니면 null. 'discover' 는 미리 만든 화면 칸 이름 */
export function routeForHash(hash) {
  const h = String(hash || '');
  if (h.includes('?')) return null;
  const path = h.replace(/^#\/?/, '');
  if (path === '' || path === 'home') return 'home';
  if (path === 'teams' || path === 'discover') return 'discover';
  return null;
}

/** 미리 만든 화면을 믿어도 되나 — 지금 랩 데이터(generated_at·data_end)로 만든 것이고 그 화면이 있을 때만 */
export function fpUsable(fp, meta, route) {
  if (!fp || !meta || fp.version !== FP_VERSION) return false;
  if (!meta.generated_at || fp.generated_at !== meta.generated_at || fp.data_end !== meta.data_end) return false;
  // 보조 데이터(알림·검수 목록 등)를 다시 만든 뒤면 안 씀 — 칸이 없는 옛 파일은 generated_at 만 봄
  if ('extras_updated_at' in fp && fp.extras_updated_at !== (meta.extras_updated_at || '')) return false;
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

/**
 * '내 목록' 상태 — 미리 만든 화면은 빈 저장소로 떴으므로 이미 담은 사람에겐 담기 단추·처음 시작하기 카드를 바로 고친다.
 * (규칙은 진짜 화면과 같음: ui.js watchButtonHtml · components/onboarding_cards.js)
 * @returns {{watched: Set<string>, done: {watch: boolean, filter: boolean, venue: boolean}}}
 */
export function personalState(storage) {
  const teams = readMineSection('teams', storage).filter(t => t && typeof t.team_key === 'string');   // state.js getWatchlist
  const venues = readMineSection('venues', storage).filter(v => typeof v === 'string' && v.trim());   // venue_subs.js listVenueSubs
  const filters = readMineSection('filters', storage).filter(savedFilterOk);
  return {
    watched: new Set(teams.map(t => t.team_key)),
    done: { watch: teams.length > 0, filter: filters.length > 0, venue: venues.length > 0 },
  };
}

/** saved_filters.js validItem 과 같은 규칙 (그 모듈은 state.js 를 불러 여기서 못 씀) */
function savedFilterOk(it) {
  return Boolean(it && typeof it === 'object' && typeof it.id === 'string' && typeof it.name === 'string'
    && typeof it.hash === 'string' && /^#\/(candidates|discover|teams)\b/.test(it.hash)
    && it.spec && typeof it.spec === 'object');
}

/** 처음 시작하기 머리 글자의 '완료 N / M' 만 바꿈 */
export function onboardMetaHtml(html, doneCount, total) {
  return String(html).replace(/완료 \d+ \/ \d+/, `완료 ${doneCount} / ${total}`);
}

function markWatched(btn) {
  btn.classList.add('btn-active');
  btn.setAttribute('aria-pressed', 'true');
  const full = btn.querySelector('.watch-lbl-full');
  if (full) {
    full.textContent = WATCH_LABELS.on;
    const short = btn.querySelector('.watch-lbl-short');
    if (short) short.textContent = '★';
    const al = btn.getAttribute('aria-label');
    if (al) btn.setAttribute('aria-label', al.replace(new RegExp(`${WATCH_LABELS.off}$`), WATCH_LABELS.on));
  } else {
    btn.textContent = `★ ${WATCH_LABELS.on}`;
  }
}

/** 미리 만든 화면에 '내 목록' 상태 반영 (담은 팀 단추 · 끝낸 처음 시작하기 카드) */
export function applyPersonal(root, state) {
  if (state.watched.size) {
    root.querySelectorAll('[data-watch-key]').forEach((b) => { if (state.watched.has(b.getAttribute('data-watch-key'))) markWatched(b); });
  }
  const strip = root.querySelector('#todayOnboardStrip');
  if (!strip) return;
  const cards = [...strip.querySelectorAll('[data-onboard-task]')];
  const done = cards.filter(c => state.done[c.getAttribute('data-onboard-task')]);
  if (cards.length && done.length === cards.length) { strip.remove(); return; }
  done.forEach(c => c.remove());
  const meta = strip.querySelector('.onboard-meta');
  if (meta && done.length) meta.innerHTML = onboardMetaHtml(meta.innerHTML, done.length, cards.length);
}

// ---------- 팀·공연장 첫 진입 뼈대: 엔진 전에 주소만으로 머리(이름)·탭 자리 ----------

const SHELL_TABS = { team: TEAM_TAB_LABELS, venue: VENUE_TAB_LABELS };

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/** '#/team/<키>[/<탭>]' · '#/venue/<이름>[/<탭>]' → { kind, key, tab } (조건 붙은 주소·깨진 주소는 null) */
export function shellRoute(hash) {
  const h = String(hash || '');
  if (h.includes('?')) return null;
  const [kind, rawKey, tab] = h.replace(/^#\/?/, '').split('/');
  if (!SHELL_TABS[kind] || !rawKey) return null;
  let key;
  try { key = decodeURIComponent(rawKey); } catch (_) { return null; }
  return { kind, key, tab: Object.hasOwn(SHELL_TABS[kind], tab || '') ? tab : 'overview' };
}

const SKEL_LINES = '<div class="skel-line skel-w-50"></div><div class="skel-line skel-w-70"></div>';
const SKEL_CARDS = `<div class="skel-quad">${'<div class="skel-card"><div class="skel-line skel-w-40"></div><div class="skel-line skel-w-70" style="height:20px;"></div><div class="skel-line skel-w-50"></div></div>'.repeat(4)}</div>`;

function shellTabsHtml(r) {
  const base = `#/${r.kind}/${encodeURIComponent(r.key)}`;
  const cls = r.kind === 'team' ? 'team-toc-link team-tab' : 'venue-tab';
  return Object.entries(SHELL_TABS[r.kind]).map(([tab, label]) => (
    `<a class="${cls}${tab === r.tab ? ' is-active' : ''}" href="${esc(tab === 'overview' ? base : `${base}/${tab}`)}"${tab === r.tab ? ' aria-current="page"' : ''}>${esc(label)}</a>`)).join('');
}

/** 뼈대 HTML — 진짜 화면(views/team.js · views/venue.js)과 같은 머리·탭 자리. name 이 없으면 주소 키 */
export function shellHtml(r, name) {
  const title = esc(name || r.key);
  if (r.kind === 'team') {
    return `<div class="skeleton-wrap fp-shell" data-fp-shell="team" aria-busy="true" aria-label="팀 페이지 불러오는 중">
      <div class="action-banner"><div class="team-head">
        <div class="team-avatar-col"><div class="skel-avatar" style="width:72px;height:72px;border-radius:14px;"></div></div>
        <div><div class="team-title-row"><h1 class="action-banner-title">${title}</h1></div>${SKEL_LINES}</div>
      </div></div>
      <nav class="team-toc team-tabs" aria-label="팀 페이지 탭">${shellTabsHtml(r)}</nav>
      ${SKEL_CARDS}
    </div>`;
  }
  return `<div class="skeleton-wrap fp-shell" data-fp-shell="venue" aria-busy="true" aria-label="공연장 페이지 불러오는 중">
    <div class="venue-sticky"><div class="venue-sticky-row"><h1 class="venue-name">${title}</h1></div>
      <nav class="venue-tabs" aria-label="공연장 탭">${shellTabsHtml(r)}</nav></div>
    <section class="venue-head">${SKEL_LINES}</section>
    ${SKEL_CARDS}
  </div>`;
}

/** 담아 둔 팀이면 그 표시 이름 (공연장은 주소 이름이 곧 이름) */
function savedName(r) {
  if (r.kind !== 'team') return '';
  try {
    return readMineSection('teams').find(t => t?.team_key === r.key)?.display_name || '';
  } catch (_) {
    return '';
  }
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
  if (!shown || !root) return;
  if (shown.shell) {
    const sr = shellRoute(location.hash);
    if (sr && root.classList.contains('is-first-paint')) { root.innerHTML = shellHtml(sr, savedName(sr)); return; }
  } else if (routeForHash(location.hash) === shown.route) {
    return;
  }
  if (root.classList.contains('is-first-paint')) root.innerHTML = shown.skeleton;
  clearMarks(root);
  shown = null;
}

function markShown(root) {
  root.classList.add('is-first-paint');
  root.setAttribute('aria-busy', 'true');
  root.dataset.skelPending = 'first-paint';   // 점검 도구(READY)가 진짜 화면 전엔 '다 그림'으로 보지 않게 — app.js 가 지움
  document.getElementById('topStatus')?.classList.add('busy');
  window.addEventListener('hashchange', onHashBeforeReady);
}

/** 팀·공연장 주소면 엔진 전에 머리·탭 뼈대를 바로 (받을 것 없음). 넣었으면 true */
export function showShell() {
  const r = shellRoute(location.hash);
  const root = document.getElementById('viewRoot');
  if (!r || !root || !root.querySelector('.skeleton-wrap')) return false;
  shown = { route: `shell:${r.kind}`, signature: null, skeleton: root.innerHTML, shell: true };
  root.innerHTML = shellHtml(r, savedName(r));
  markShown(root);
  return true;
}

/** 조건 없는 홈·발굴이고 앱이 아직 안 그렸으면 미리 만든 화면을 넣는다. 넣었으면 true */
export async function showFirstPaint() {
  const route = routeForHash(location.hash);
  const root = document.getElementById('viewRoot');
  if (!route) return showShell();
  if (!root || !root.querySelector('.skeleton-wrap')) return false;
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
  try { applyPersonal(root, personalState()); } catch (_) { /* 저장소를 못 읽으면 처음 상태 그대로 — 엔진 화면이 곧 바로잡음 */ }
  markShown(root);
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
  if (exp.shell || routeForHash(location.hash) !== exp.route) return [];   // 뼈대는 맞춰 볼 숫자가 없음
  const diff = diffSignatures(exp.signature, fpSignature(root, exp.route));
  lastCheck = { route: exp.route, diff };
  if (diff.length) console.warn(`첫 화면 미리 계산과 엔진 결과가 달라 엔진 값으로 바꿨어요 (${exp.route}: ${diff.join(', ')})`);
  return diff;
}

if (typeof document !== 'undefined' && typeof window !== 'undefined') {
  showFirstPaint().catch(() => false);
}
