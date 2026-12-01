// 개발 중 임시 — 지울 때 이 파일·css/dev_feedback.css·app.js의 import 한 줄을 지운다 (2026-11-29).
// 모든 화면 오른쪽 아래 '피드백' 단추 → 작은 창(종류 칩 + 글 상자) → GitHub 새 이슈(미리 채운 새 탭) 또는 브라우저에 모아 두기.
// 지금 화면 주소·기준일·화면 폭·테마·보고 있는 팀·공연장 이름을 자동으로 같이 담는다. 순수 함수는 tests/js/dev_feedback.test.mjs.

export const KINDS = ['디자인', '데이터 틀림', '기능', '기타'];
/** 단추·창 이름 — 화면 아래 '데이터 오류 신고'(ui.js DATA_REPORT_LABEL)와 헷갈리지 않게 (2026-11-29) */
export const DEV_FEEDBACK_LABEL = '개발 중 의견';
/** 이 폭부터는 위쪽 띠('내보내기' 옆)에 붙인다 — 오른쪽 아래에 뜨면 표 오른쪽 끝 단추(담기·▶)를 가림 (2026-11-29) */
export const DOCK_MIN_WIDTH = 961;

/** @param {number} width 화면 폭 @returns {'top'|'float'} */
export function dockPlace(width) {
  return Number(width) >= DOCK_MIN_WIDTH ? 'top' : 'float';
}
export const ISSUE_BASE = 'https://github.com/leegmyung/gigle-research/issues/new';
export const MAX_URL = 7000;          // GitHub·브라우저 주소 길이 한도(약 8KB)보다 여유 있게
const TITLE_MAX = 80;
const STORE_KEY = 'gr_dev_feedback_v1';
const STORE_LIMIT = 200;              // 브라우저에 모아 두는 최대 개수 (오래된 것부터 버림)
const CUT_NOTE = "\n\n…(길어서 잘림 — 전체는 '모아 둔 피드백 복사'로)";
const VIA_LABELS = { github: 'GitHub', saved: '브라우저에 저장' };

const SCREEN_LABELS = {
  '': '홈', home: '홈', today: '홈', teams: '팀 목록', discover: '팀 목록', candidates: '팀 목록', charts: '차트',
  scene: '씬 지도', gigs: '공연 일정',
  venues: '공연장 목록', venue: '공연장', cities: '도시', city: '도시', festivals: '페스티벌', festival: '페스티벌',
  team: '팀', alerts: '알림', review: '검수', mine: '내 목록', watchlist: '내 목록', compare: '비교',
  search: '검색', help: '사용 안내', verify: '검증', quality: '데이터 품질', sql: 'SQL',
};
const ENTITY_KINDS = { team: '팀', venue: '공연장', festival: '페스티벌', city: '도시' };

function hashParts(hash) {
  const path = String(hash || '').replace(/^#\/?/, '').split('?')[0];
  return path.split('/');
}

function safeDecode(s) {
  try { return decodeURIComponent(s); } catch (_) { return s; }
}

/** '#/team/pcr/gigs' → '팀' (모르는 주소는 첫 칸 그대로) */
export function screenLabel(hash) {
  const head = hashParts(hash)[0];
  return SCREEN_LABELS[head] ?? head;
}

/** 주소에서 보고 있는 팀·공연장·페스티벌·도시 — 없으면 null */
export function entityFromHash(hash) {
  const [head, key] = hashParts(hash);
  if (!ENTITY_KINDS[head] || !key) return null;
  return { kind: ENTITY_KINDS[head], key: safeDecode(key) };
}

export function themeLabel(theme) {
  return theme === 'dark' ? '블랙' : '화이트';
}

/** '[피드백] 화면이름 — 첫 줄' (글이 비면 종류) */
export function buildTitle(entry) {
  const first = String(entry.text || '').trim().split('\n')[0].trim() || entry.kind || '';
  const title = `[피드백] ${screenLabel(entry.hash)} — ${first}`;
  return title.length > TITLE_MAX ? `${title.slice(0, TITLE_MAX - 1)}…` : title;
}

function infoLines(entry) {
  return [
    `- 종류: ${entry.kind || '기타'}`,
    `- 화면: ${entry.hash || '#/home'}`,
    `- 기준일: ${entry.asOf || '-'}`,
    `- 화면 폭: ${entry.width || '-'}px`,
    `- 테마: ${themeLabel(entry.theme)}`,
    ...(entry.entity ? [`- 보고 있던 것: ${entry.entity}`] : []),
    `- 남긴 때: ${entry.at || '-'}`,
  ];
}

/** 이슈 본문: 글 + 구분선 + 자동으로 담은 정보 */
export function buildBody(entry, text = entry.text) {
  return [String(text || '').trim(), '', '---', '_자동으로 담은 정보 (개발 중 임시 피드백 단추)_', ...infoLines(entry)].join('\n');
}

function makeUrl(entry, body) {
  const q = new URLSearchParams({ labels: 'feedback', title: buildTitle(entry), body });
  return `${ISSUE_BASE}?${q.toString()}`;
}

/** 미리 채운 새 이슈 주소 — 한도를 넘으면 글만 잘라 맞춤(정보 줄은 남김) */
export function issueUrl(entry, { maxLen = MAX_URL } = {}) {
  const full = makeUrl(entry, buildBody(entry));
  if (full.length <= maxLen) return full;
  const text = String(entry.text || '').trim();
  let lo = 0;
  let hi = text.length;
  while (lo < hi) {                       // 맞는 가장 긴 앞부분을 찾음
    const mid = Math.ceil((lo + hi) / 2);
    if (makeUrl(entry, buildBody(entry, text.slice(0, mid) + CUT_NOTE)).length <= maxLen) lo = mid;
    else hi = mid - 1;
  }
  return makeUrl(entry, buildBody(entry, text.slice(0, lo) + CUT_NOTE));
}

export function readEntries(storage) {
  try {
    const list = JSON.parse(storage?.getItem(STORE_KEY) || '[]');
    return Array.isArray(list) ? list : [];
  } catch (_) {
    return [];
  }
}

/** 하나 더해 새 목록을 돌려줌 — 저장이 막혀도(사생활 보호 창 등) 목록은 돌려줌 */
export function addEntry(storage, entry) {
  const next = [...readEntries(storage), entry].slice(-STORE_LIMIT);
  try { storage?.setItem(STORE_KEY, JSON.stringify(next)); } catch (_) { /* 저장 불가 — 화면 표시만 */ }
  return next;
}

export function clearEntries(storage) {
  try { storage?.removeItem(STORE_KEY); } catch (_) { /* 저장 불가 */ }
}

/** 모아 둔 피드백을 한 번에 붙여 넣을 글 */
export function entriesText(entries) {
  return (entries || []).map(e => `## ${buildTitle(e)}\n\n${buildBody(e)}`).join('\n\n');
}

function csvCell(v) {
  const s = String(v ?? '');
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function entriesCsv(entries) {
  const head = ['남긴 때', '종류', '화면', '기준일', '화면 폭', '테마', '보고 있던 것', '내용', '보낸 길'];
  const rows = (entries || []).map(e => [e.at, e.kind, e.hash, e.asOf, e.width, themeLabel(e.theme), e.entity,
    String(e.text || '').trim(), VIA_LABELS[e.via] || e.via || ''].map(csvCell).join(','));
  return [head.join(','), ...rows].join('\r\n');
}

// ---------- 화면 (브라우저에서만) ----------

function nowText() {
  const d = new Date();
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function store() {
  try { return window.localStorage; } catch (_) { return null; }
}

async function currentAsOf() {
  try {
    const { appState } = await import('./state.js');
    return appState.cfg?.as_of || appState.dataEnd || '';
  } catch (_) {
    return '';
  }
}

function currentEntity() {
  const ent = entityFromHash(location.hash);
  if (!ent) return '';
  const h1 = document.querySelector('#viewRoot h1');
  const name = h1?.textContent.trim().replace(/\s+/g, ' ') || ent.key;
  return `${ent.kind} ${name.slice(0, 60)}`;
}

async function collectEntry(kind, text) {
  return {
    kind, text,
    hash: location.hash || '#/home',
    asOf: await currentAsOf(),
    width: window.innerWidth,
    theme: document.documentElement.dataset.theme || 'light',
    entity: currentEntity(),
    at: nowText(),
  };
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (_) {
    const ta = Object.assign(document.createElement('textarea'), { value: text });
    document.body.append(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  }
}

function download(name, text) {
  const url = URL.createObjectURL(new Blob(['﻿', text], { type: 'text/csv;charset=utf-8' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const PANEL_HTML = `
  <div class="dev-fb-head">
    <strong id="devFbTitle">${DEV_FEEDBACK_LABEL}</strong>
    <span class="dev-fb-tag">개발 중 임시</span>
    <button type="button" class="dev-fb-x" data-fb="close" aria-label="${DEV_FEEDBACK_LABEL} 창 닫기">×</button>
  </div>
  <div class="dev-fb-kinds" role="radiogroup" aria-label="의견 종류">
    ${KINDS.map((k, i) => `<button type="button" class="dev-fb-chip" role="radio" aria-checked="${i === 0}" data-kind="${k}">${k}</button>`).join('')}
  </div>
  <p class="dev-fb-hint small muted">화면 쓰기·디자인 의견을 받아요. 팀·공연장 정보가 틀렸다면 그 화면 아래 '데이터 오류 신고 ↗'가 더 빨라요.</p>
  <label class="dev-fb-label" for="devFbText">무엇이 이상한가요?</label>
  <textarea id="devFbText" class="dev-fb-text" rows="4" placeholder="예: 이 팀 공연 수가 실제보다 많아요"></textarea>
  <p class="dev-fb-ctx" id="devFbCtx"></p>
  <div class="dev-fb-actions">
    <button type="button" class="btn btn-primary" data-fb="github">GitHub로 보내기</button>
    <button type="button" class="btn" data-fb="save">브라우저에 저장</button>
  </div>
  <p class="dev-fb-status" id="devFbStatus" role="status" aria-live="polite"></p>
  <div class="dev-fb-saved">
    <span id="devFbCount">모아 둔 의견 0개</span>
    <button type="button" class="dev-fb-link" data-fb="copy">복사</button>
    <button type="button" class="dev-fb-link" data-fb="csv">CSV</button>
    <button type="button" class="dev-fb-link" data-fb="clear">비우기</button>
  </div>`;

const BOTTOM_BARS = '.mini-player, .compare-tray';   // 화면 아래 고정 띠 (components/mini_player.js, compare_tray.js)
const BAR_GAP = 8;

/** 미니 플레이어·비교 띠가 떠 있으면 그 윗변 위로 단추·창을 올린다 (띠 높이는 화면 폭·내용마다 달라 직접 잼) */
function liftAboveBars(btn, panel) {
  const watched = new WeakSet();
  const resize = typeof ResizeObserver === 'function' ? new ResizeObserver(() => apply()) : null;
  function apply() {
    let lift = 0;
    document.querySelectorAll(BOTTOM_BARS).forEach(el => {
      if (resize && !watched.has(el)) { watched.add(el); resize.observe(el); }
      const r = el.getBoundingClientRect();
      if (!el.hidden && r.height > 0) lift = Math.max(lift, window.innerHeight - r.top);
    });
    const value = lift ? `${Math.round(lift + BAR_GAP)}px` : '';
    btn.style.setProperty('--fb-lift', value);
    panel.style.setProperty('--fb-lift', value);
  }
  new MutationObserver(apply).observe(document.body, { attributes: true, attributeFilter: ['class'], childList: true });
  window.addEventListener('resize', apply);
  apply();
}

function mount() {
  if (document.getElementById('devFbBtn')) return;
  const css = Object.assign(document.createElement('link'), { rel: 'stylesheet', href: new URL('./css/dev_feedback.css', import.meta.url).href });
  document.head.append(css);

  const btn = Object.assign(document.createElement('button'), { type: 'button', id: 'devFbBtn', className: 'dev-fb-btn', textContent: DEV_FEEDBACK_LABEL });
  btn.setAttribute('aria-expanded', 'false');
  btn.setAttribute('aria-controls', 'devFbPanel');
  const panel = Object.assign(document.createElement('section'), { id: 'devFbPanel', className: 'dev-fb-panel', hidden: true, innerHTML: PANEL_HTML });
  panel.setAttribute('aria-labelledby', 'devFbTitle');
  const topSlot = dockPlace(window.innerWidth) === 'top' ? document.getElementById('exportMenuWrap') : null;
  if (topSlot) {
    btn.classList.add('is-docked');
    panel.classList.add('is-docked');
    topSlot.before(btn);
    document.body.append(panel);
  } else {
    document.body.append(btn, panel);
  }

  const $ = sel => panel.querySelector(sel);
  const textBox = $('#devFbText');
  let kind = KINDS[0];

  const refreshCount = () => {
    const n = readEntries(store()).length;
    $('#devFbCount').textContent = `모아 둔 의견 ${n}개`;
    panel.querySelectorAll('[data-fb="copy"], [data-fb="csv"], [data-fb="clear"]').forEach(b => { b.disabled = n === 0; });
  };
  const status = msg => { $('#devFbStatus').textContent = msg; };
  const refreshCtx = async () => {
    const e = await collectEntry(kind, '');
    $('#devFbCtx').textContent = `같이 담김: ${screenLabel(e.hash)} · 기준일 ${e.asOf || '-'} · ${e.width}px · ${themeLabel(e.theme)}${e.entity ? ` · ${e.entity}` : ''}`;
  };
  const setOpen = open => {
    panel.hidden = !open;
    btn.setAttribute('aria-expanded', String(open));
    if (!open) { btn.focus(); return; }
    status('');
    refreshCount();
    refreshCtx();
    textBox.focus();
  };

  liftAboveBars(btn, panel);
  btn.addEventListener('click', () => setOpen(panel.hidden));
  panel.addEventListener('keydown', ev => { if (ev.key === 'Escape') setOpen(false); });
  window.addEventListener('hashchange', () => { if (!panel.hidden) refreshCtx(); });

  panel.addEventListener('click', async ev => {
    const chip = ev.target.closest('[data-kind]');
    if (chip) {
      kind = chip.dataset.kind;
      panel.querySelectorAll('[data-kind]').forEach(c => c.setAttribute('aria-checked', String(c === chip)));
      return;
    }
    const act = ev.target.closest('[data-fb]')?.dataset.fb;
    if (!act) return;
    if (act === 'close') { setOpen(false); return; }
    if (act === 'github' || act === 'save') {
      if (!textBox.value.trim()) { status('내용을 한 줄이라도 적어 주세요.'); textBox.focus(); return; }
      const entry = { ...(await collectEntry(kind, textBox.value)), via: act === 'github' ? 'github' : 'saved' };
      addEntry(store(), entry);                         // GitHub로 보내도 브라우저에 한 부 남김
      if (act === 'github') window.open(issueUrl(entry), '_blank', 'noopener');
      textBox.value = '';
      refreshCount();
      status(act === 'github' ? '보냈어요 — 새 탭에서 GitHub 이슈 만들기를 눌러 마무리해 주세요.' : '보냈어요 — 브라우저에 저장했어요.');
      return;
    }
    const entries = readEntries(store());
    if (act === 'copy') status((await copyText(entriesText(entries))) ? `${entries.length}개를 복사했어요.` : '복사하지 못했어요.');
    if (act === 'csv') { download(`feedback_${nowText().slice(0, 10)}.csv`, entriesCsv(entries)); status('CSV를 내려받았어요.'); }
    if (act === 'clear' && window.confirm(`모아 둔 피드백 ${entries.length}개를 지울까요?`)) { clearEntries(store()); refreshCount(); status('비웠어요.'); }
  });
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount, { once: true });
  else mount();
}
