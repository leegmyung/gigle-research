/**
 * 사람 검수 (2026-11-29) — docs/lab/data/review_queue.csv(scripts/review_queue.py)를 읽어
 * 팀 줄·팀 머리의 '검수 필요(이유)' 배지, #/review 이유별 목록, 맞음/틀림/모름+메모(브라우저 저장), 결과 CSV 를 만든다.
 * 순수 부분은 tests/js/review_brief.test.mjs.
 */
import { escapeHtml, SOURCE_LABELS } from './ui.js';
import { easyEventText, easyWebNote } from './easy_terms.js';

export const REVIEW_CSV = 'lab/data/review_queue.csv';
export const TODAY_CSV = 'lab/data/review_today.csv';       // 오늘 먼저 볼 20개 (scripts/review_queue.py · review_assist.py)
export const SAMPLE_CSV = 'lab/data/quality_sample.csv';   // 정확도 표본 검사 (scripts/quality_sample.py) — 배지에는 안 씀
const STORE_KEY = 'gr_review_v1';
export const VERDICTS = Object.freeze([
  { id: 'right', label: '맞음' },
  { id: 'wrong', label: '틀림' },
  { id: 'unsure', label: '모름' },
]);
const VERDICT_LABEL = Object.fromEntries(VERDICTS.map(v => [v.id, v.label]));

let rowsCache = null;          // 읽은 검수 목록
let byTeam = new Map();        // 팀 키 → 줄들(우선순위 순)
let loading = null;
let memory = {};               // 저장소가 막혔을 때 이 탭에서만

/** 따옴표·쉼표·줄바꿈을 지키는 작은 CSV 읽기 */
export function parseReviewCsv(text) {
  const src = String(text || '');
  const out = [];
  let row = [];
  let cell = '';
  let quoted = false;
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (quoted) {
      if (ch === '"' && src[i + 1] === '"') { cell += '"'; i++; } else if (ch === '"') quoted = false; else cell += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ',') { row.push(cell); cell = ''; } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && src[i + 1] === '\n') i++;
      row.push(cell); cell = '';
      if (row.some(c => c !== '')) out.push(row);
      row = [];
    } else cell += ch;
  }
  if (cell !== '' || row.length) { row.push(cell); if (row.some(c => c !== '')) out.push(row); }
  if (out.length < 2) return [];
  const head = out[0];
  return out.slice(1).map(r => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ''])));
}

function csvCell(v) {
  const s = String(v ?? '');
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** 읽은 줄을 기억(배지용) */
export function setReviewRows(rows) {
  rowsCache = Array.isArray(rows) ? rows : [];
  byTeam = new Map();
  for (const r of [...rowsCache].sort((a, b) => Number(a.priority) - Number(b.priority))) {
    if (!byTeam.has(r.team_key)) byTeam.set(r.team_key, []);
    byTeam.get(r.team_key).push(r);
  }
}

export function resetReviewMemory() {
  rowsCache = null;
  byTeam = new Map();
  loading = null;
  sampleLoading = null;
  todayLoading = null;
  memory = {};
}

/** 검수 목록 한 번만 받기 — 파일이 없거나 실패하면 빈 목록(배지 없음) */
export function loadReviewQueue() {
  if (rowsCache) return Promise.resolve(rowsCache);
  if (!loading) {
    loading = fetch(REVIEW_CSV, { cache: 'no-cache' })
      .then(r => (r.ok ? r.text() : ''))
      .catch(() => '')
      .then((text) => { setReviewRows(parseReviewCsv(text)); return rowsCache; });
  }
  return loading;
}

let sampleLoading = null;

/** 표본 검사 줄인가 — 이유 코드가 'sample_<항목>@<달>' */
export function isSampleRow(row) {
  return /^sample_[a-z_]+@\d{4}-\d{2}$/.test(String(row?.reason || ''));
}

/** 검수 화면에 보일 줄 = 검수 목록 + 표본 줄(뒤에). 표본은 '검수 필요' 배지를 만들지 않게 따로 둔다 */
export function withSampleRows(queueRows, sampleRows) {
  // 표본은 기계가 먼저 본 답 순서로: 불일치 → 판단 없음 → 일치 (같은 답끼리는 원래 순서) — 사람은 위에서부터 보면 된다
  const order = { disagree: 0, '': 1, agree: 2 };
  const sample = (sampleRows || []).filter(isSampleRow).map((r, i) => ({ r, i }))
    .sort((a, b) => (order[a.r.machine || ''] ?? 1) - (order[b.r.machine || ''] ?? 1) || a.i - b.i).map(x => x.r);
  return [...(queueRows || []), ...sample];
}

/** 표본 줄의 '기계가 먼저 본 답'(scripts/sample_precheck.py) — 다른 출처와 일치·불일치 꼬리표 + 한 줄 근거. 표본이 아니면 '' */
export function machineBadgeHtml(row) {
  const note = escapeHtml(row?.machine_note || '');
  if (row?.machine === 'agree') return `<div class="small rv-machine-line"><span class="rv-machine is-agree">다른 출처와 일치</span>${note ? ` <span class="muted">${note}</span>` : ''}</div>`;
  if (row?.machine === 'disagree') return `<div class="small rv-machine-line"><span class="rv-machine is-disagree">다른 출처와 불일치</span>${note ? ` <span class="muted">${note}</span>` : ''}</div>`;
  return note ? `<div class="small muted rv-machine-line">기계 판단 없음 — ${note}</div>` : '';
}

/** 웹 확인 기록 — 사람에게 넘기기 전에 검색해 본 날짜·결과 한 줄·열어 본 링크 (config/review_web_checks.json). 기록이 없으면 '' */
export function webCheckHtml(row) {
  if (!row?.web_checked) return '';
  let urls = [];
  try {
    const parsed = row.web_links ? JSON.parse(row.web_links) : [];
    if (Array.isArray(parsed)) urls = parsed.filter(u => /^https?:\/\//i.test(String(u || '')));
  } catch (_) { /* 깨진 칸 → 링크 없이 */ }
  const links = urls.map((u, i) => ` <a class="rv-link" href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer">본 곳 ${i + 1} ↗</a>`).join('');
  const note = row.web_note ? ` — ${escapeHtml(easyWebNote(row.web_note))}` : '';   // 안쪽 파일 이름은 쉬운 말로(자료는 그대로)
  return `<div class="small rv-web"><span class="rv-web-tag">웹 검색으로 먼저 확인 (${escapeHtml(row.web_checked)})</span>${note}${links}</div>`;
}

/** 표본 검사 목록 한 번만 받기 — 파일이 없거나 실패하면 빈 목록 */
export function loadReviewSample() {
  if (!sampleLoading) {
    sampleLoading = fetch(SAMPLE_CSV, { cache: 'no-cache' })
      .then(r => (r.ok ? r.text() : ''))
      .catch(() => '')
      .then(text => parseReviewCsv(text).filter(isSampleRow));
  }
  return sampleLoading;
}

let todayLoading = null;
const SECONDS_PER_ROW = 30;      // 근거가 펼쳐져 있을 때 한 줄 보는 데 드는 시간(어림)

/** 오늘 먼저 볼 줄 한 번만 받기 — 파일이 없거나 실패하면 빈 목록(묶음 생략) */
export function loadReviewToday() {
  if (!todayLoading) {
    todayLoading = fetch(TODAY_CSV, { cache: 'no-cache' })
      .then(r => (r.ok ? r.text() : ''))
      .catch(() => '')
      .then(text => parseReviewCsv(text).sort((a, b) => Number(a.today_order) - Number(b.today_order)));
  }
  return todayLoading;
}

/** 그 줄을 판단할 때 열어 볼 링크 [{label, url}] — links 칸(JSON [[이름, 주소]])이 먼저, 없으면 evidence_url 하나 */
export function rowLinks(row) {
  const ok = u => /^https?:\/\//i.test(String(u || ''));
  let list = [];
  try {
    const parsed = row?.links ? JSON.parse(row.links) : [];
    if (Array.isArray(parsed)) list = parsed.filter(x => Array.isArray(x) && ok(x[1])).map(x => ({ label: String(x[0] || '열기'), url: String(x[1]) }));
  } catch (_) { /* 깨진 칸 → 아래 evidence_url */ }
  if (!list.length && ok(row?.evidence_url)) list = [{ label: '열기', url: row.evidence_url }];
  return list;
}

export function linksHtml(row) {
  const list = rowLinks(row);
  if (!list.length) return '<span class="muted">—</span>';
  return list.map(l => `<a class="rv-link" href="${escapeHtml(l.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(l.label)} ↗</a>`).join(' ');
}

// 이유마다 '맞음'의 뜻이 다르다(의심이 맞다 / 값이 맞다) — 줄마다 적어 준다. scripts/apply_review.py 의 규칙과 같은 뜻.
const VERDICT_HELP = Object.freeze({
  established: '맞음 = 기성 팀이 맞다(데뷔한 지 5년 넘음) · 틀림 = 신인이 맞다(옛 기록은 다른 팀이거나 잘못 붙은 것)',
  namesake: '맞음 = 다른 사람(동명이인) 프로필이 붙어 있다 · 틀림 = 이 팀 프로필이 맞다',
  duplicate: '맞음 = 두 이름은 같은 팀이다 · 틀림 = 서로 다른 팀이다',
  link_mid: '맞음 = 이 팀의 계정·표기가 맞다 · 틀림 = 다른 팀 것이 섞였다',
  newcomer_unverified: '맞음 = 신인이 맞다(최근 3년 안 데뷔) · 틀림 = 신인이 아니다(메모에 데뷔 연도)',
  display_name: '맞음 = 이름 표기가 이상하다(메모에 바른 이름) · 틀림 = 공식 표기가 맞다',
  genre: '맞음 = 적힌 장르가 맞다 · 틀림 = 다르다(메모에 맞는 장르)',
  sample: '맞음 = 적힌 값이 실제와 같다 · 틀림 = 다르다(메모에 맞는 값)',
  venue: '맞음 = KOPIS 공연시설과 우리 공연장이 같은 공연장이다 · 틀림 = 같은 주소의 다른 공연장이다',
  venue_type: '맞음 = 지금 적힌 종류·크기가 맞다 · 틀림 = 다르거나 비어 있다(메모에 종류 — 라이브클럽·카페·바·소극장·홀 — 와 수용 인원)',
});

/**
 * 검수 줄의 이름 링크 — 공연장 짝 확인(team_key 'venue:<KOPIS 시설 ID>', 이름 'KOPIS 이름 ↔ 우리 공연장')은 우리 공연장 페이지로.
 * @param {{team_key?: string, display_name?: string}} r
 * @returns {string}
 */
export function subjectHref(r) {
  const key = String(r?.team_key || '');
  if (key.startsWith('venue_type:')) return `#/venue/${encodeURIComponent(key.slice('venue_type:'.length))}`;   // 공연장 종류·크기 확인
  if (!key.startsWith('venue:')) return `#/team/${encodeURIComponent(key)}`;
  const ours = String(r?.display_name || '').split(' ↔ ')[1]?.trim();
  return ours ? `#/venue/${encodeURIComponent(ours)}` : '#/venues';
}

export function verdictHelp(reason) {
  const r = String(reason || '');
  return VERDICT_HELP[r.startsWith('sample_') ? 'sample' : r] || '';
}

/** 오늘 볼 줄 진행 — {total, done, text('약 N분' | '모두 확인했어요')} */
export function todayEta(rows, verdicts) {
  const total = (rows || []).length;
  const done = (rows || []).filter(r => verdicts?.[verdictKey(r)]?.verdict).length;
  const minutes = Math.ceil(((total - done) * SECONDS_PER_ROW) / 60);
  return { total, done, text: total - done > 0 ? `약 ${minutes}분` : '모두 확인했어요' };
}

/** 맞음/틀림/모름 단추 + 메모 칸 (검수 목록 줄·오늘 볼 줄 공용) */
export function verdictControlsHtml(row, v) {
  const k = escapeHtml(verdictKey(row));
  const name = escapeHtml(row.display_name || row.team_key);
  const btns = VERDICTS.map(x => `<button type="button" class="btn btn-sm rv-v${v?.verdict === x.id ? ' is-on' : ''}" data-rv-key="${k}" data-rv-verdict="${x.id}" aria-pressed="${v?.verdict === x.id}">${x.label}</button>`).join('');
  return `<div class="rv-btns" role="group" aria-label="${name} 검수">${btns}</div>
        <input class="input rv-memo" data-rv-memo="${k}" value="${escapeHtml(v?.memo || '')}" placeholder="메모 (예: 동명이인, 2019 데뷔)" maxlength="500" aria-label="${name} 메모">`;
}

/** 오늘 먼저 볼 줄 — 접지 않고 근거 문장·한 줄 요약·판정 뜻·링크를 모두 펼쳐 보인다 */
export function todayRowHtml(r, v) {
  const sub = [r.today_group, r.rank ? `후보 ${r.rank}위` : '', r.is_outcome === '1' && r.today_group !== '수상·선정 팀' ? '수상·선정 팀' : '']
    .filter(Boolean).join(' · ');
  const help = verdictHelp(r.reason);
  return `
    <tr data-rv-row="${escapeHtml(verdictKey(r))}" class="${v?.verdict ? 'is-done' : ''}">
      <td class="num col-fit" data-label="순서">${escapeHtml(r.today_order || '')}</td>
      <td class="col-name" data-label="팀"><a href="${subjectHref(r)}"><strong>${escapeHtml(r.display_name || r.team_key)}</strong></a><div class="small muted">${escapeHtml(sub)}</div></td>
      <td class="rv-detail" data-label="확인할 것"><strong>${escapeHtml(r.reason_label || '')}</strong> — ${escapeHtml(easyWebNote(easyEventText(r.detail || '', SOURCE_LABELS)))}${r.summary ? `<div class="small muted rv-summary">${escapeHtml(r.summary)}</div>` : ''}${help ? `<div class="small rv-help">${escapeHtml(help)}</div>` : ''}${machineBadgeHtml(r)}${webCheckHtml(r)}</td>
      <td class="rv-links" data-label="근거">${linksHtml(r)}</td>
      <td class="rv-act" data-label="검수">
        ${verdictControlsHtml(r, v)}
      </td>
    </tr>`;
}

export function reviewRowsFor(teamKey) {
  return byTeam.get(teamKey) || [];
}

/** 팀 줄·팀 머리 작은 배지 '검수 필요 · 첫 이유 (+n)' — 누르면 #/review 그 팀 */
export function reviewBadgeHtml(teamKey) {
  const rows = reviewRowsFor(teamKey);
  if (!rows.length) return '';
  const labels = [...new Set(rows.map(r => r.reason_label))];
  const more = labels.length > 1 ? ` +${labels.length - 1}` : '';
  const tip = `사람이 확인할 것: ${labels.join(' · ')} — 눌러서 검수`;
  return `<a class="review-badge" href="#/review?team=${encodeURIComponent(teamKey)}" title="${escapeHtml(tip)}">검수 필요<span class="rb-why"> · ${escapeHtml(labels[0])}${more}</span></a>`;
}

/** 이유별 묶음 (우선순위 → 이유 첫 등장 순) */
export function groupByReason(rows) {
  const groups = new Map();
  for (const r of rows || []) {
    if (!groups.has(r.reason)) groups.set(r.reason, { reason: r.reason, label: r.reason_label, priority: Number(r.priority) || 9, rows: [] });
    groups.get(r.reason).rows.push(r);
  }
  return [...groups.values()].sort((a, b) => a.priority - b.priority);
}

export function verdictKey(row) {
  return `${row.team_key}|${row.reason}`;
}

function store(storage) {
  if (storage) return storage;
  try { return globalThis.localStorage || null; } catch (_) { return null; }
}

/** 저장된 검수 결과 {키: {verdict, memo, at}} — 막혔으면 이 탭 메모리 */
export function readVerdicts(storage) {
  const st = store(storage);
  try {
    const raw = st ? st.getItem(STORE_KEY) : null;
    if (raw) {
      const obj = JSON.parse(raw);
      if (obj && typeof obj === 'object') { memory = obj; return { ...obj }; }
    }
  } catch (_) { /* 저장소 막힘 → 메모리 */ }
  return { ...memory };
}

/** @returns {boolean} 브라우저에 저장됐으면 true */
export function saveVerdict(row, { verdict = '', memo = '' } = {}, storage) {
  const all = readVerdicts(storage);
  const k = verdictKey(row);
  if (!verdict && !memo) delete all[k];
  else {
    all[k] = { verdict, memo: String(memo || '').slice(0, 500), at: new Date().toISOString().slice(0, 10) };
    if (row.key_hash) all[k].kh = row.key_hash;      // 판정할 때의 핵심 값 지문 — 핵심 값이 바뀌면 다시 보게 한다(freshVerdicts)
  }
  memory = all;
  const st = store(storage);
  try {
    if (!st) return false;
    st.setItem(STORE_KEY, JSON.stringify(all));
    return true;
  } catch (_) {
    return false;
  }
}

// key_hash·sub_keys = 핵심 값 지문(scripts/review_queue.py) — scripts/apply_review.py 가 '맞음' 확인을 이 지문으로 적는다(문장이 바뀌어도 유지)
const OUT_COLS = ['team_key', 'display_name', 'reason', 'reason_label', 'verdict', 'verdict_label', 'memo', 'detail', 'checked_at',
  'key_hash', 'sub_keys'];

/**
 * 지금 줄의 핵심 값과 맞는 판정만 — 판정 뒤 핵심 값(첫 포착일·대표 장르·계정 등)이 바뀐 줄은 다시 보게 뺀다.
 * 지문 없이 저장된 옛 판정, 지문 없는 줄, 지금 목록에 없는 줄의 판정은 그대로 둔다.
 * @param {Array<object>} rows @param {Record<string, {verdict?:string, memo?:string, kh?:string}>} verdicts
 */
export function freshVerdicts(rows, verdicts) {
  const now = new Map((rows || []).map(r => [verdictKey(r), r.key_hash || '']));
  return Object.fromEntries(Object.entries(verdicts || {}).filter(([k, v]) => {
    const kh = now.get(k);
    return !kh || !v?.kh || v.kh === kh;
  }));
}

export const OUT_HEADER = OUT_COLS.join(',');
export const DETAIL_CELL = OUT_COLS.indexOf('detail');

/** 판정 지문 — 판정·메모·날짜가 그대로면 같다(올린 줄 표시 review_upload.js) */
export function verdictSig(v) {
  return `${v?.verdict || ''}|${v?.memo || ''}|${v?.at || ''}`;
}

/** CSV 한 줄 (칸 배열 → 따옴표 지킨 글) */
export function csvLine(cells) {
  return cells.map(csvCell).join(',');
}

/**
 * 결과를 적은 줄 — [{key, sig, cells}] (결과 복사·검수 결과 올리기 공용)
 * @param {Array<object>} rows @param {Record<string, {verdict?:string, memo?:string, at?:string}>} verdicts
 */
export function verdictEntries(rows, verdicts) {
  const out = [];
  for (const r of rows || []) {
    const key = verdictKey(r);
    const v = verdicts?.[key];
    if (!v || (!v.verdict && !v.memo)) continue;
    out.push({ key, sig: verdictSig(v), cells: [r.team_key, r.display_name, r.reason, r.reason_label, v.verdict || '', VERDICT_LABEL[v.verdict] || '',
      v.memo || '', r.detail, v.at || '', r.key_hash || '', r.sub_keys || ''] });
  }
  return out;
}

/** 결과를 적은 줄만 CSV 로 (사용자가 그대로 넘길 수 있게) */
export function verdictsCsv(rows, verdicts) {
  const lines = [OUT_HEADER, ...verdictEntries(rows, verdicts).map(e => csvLine(e.cells))];
  return `${lines.join('\n')}\n`;
}

export const GROUP_ROWS_SHOWN = 10;

/** 검수 이유 묶음에서 처음 보일 줄 — 기본 10줄, 펼치면(또는 이유·팀을 골랐으면) 전부 */
export function visibleGroupRows(rows, { expanded = false, limit = GROUP_ROWS_SHOWN } = {}) {
  const list = Array.isArray(rows) ? rows : [];
  const shown = expanded ? list : list.slice(0, limit);
  return { shown, hidden: list.length - shown.length };
}
