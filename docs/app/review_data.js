/**
 * 사람 검수 (2026-11-29) — docs/lab/data/review_queue.csv(scripts/review_queue.py)를 읽어
 * 팀 줄·팀 머리의 '검수 필요(이유)' 배지, #/review 이유별 목록, 맞음/틀림/모름+메모(브라우저 저장), 결과 CSV 를 만든다.
 * 순수 부분은 tests/js/review_brief.test.mjs.
 */
import { escapeHtml } from './ui.js';

export const REVIEW_CSV = 'lab/data/review_queue.csv';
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
  return [...(queueRows || []), ...(sampleRows || []).filter(isSampleRow)];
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
  else all[k] = { verdict, memo: String(memo || '').slice(0, 500), at: new Date().toISOString().slice(0, 10) };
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

const OUT_COLS = ['team_key', 'display_name', 'reason', 'reason_label', 'verdict', 'verdict_label', 'memo', 'detail', 'checked_at'];

/** 결과를 적은 줄만 CSV 로 (사용자가 그대로 넘길 수 있게) */
export function verdictsCsv(rows, verdicts) {
  const lines = [OUT_COLS.join(',')];
  for (const r of rows || []) {
    const v = verdicts[verdictKey(r)];
    if (!v || (!v.verdict && !v.memo)) continue;
    lines.push([r.team_key, r.display_name, r.reason, r.reason_label, v.verdict || '', VERDICT_LABEL[v.verdict] || '',
      v.memo || '', r.detail, v.at || ''].map(csvCell).join(','));
  }
  return `${lines.join('\n')}\n`;
}
