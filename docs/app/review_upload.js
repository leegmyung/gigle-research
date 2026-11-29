/**
 * 검수 결과 웹에서 바로 올리기 (2026-11-29) — #/review '검수 결과 올리기' 단추.
 * 서버·비밀값 없이 GitHub '새 이슈' 화면을 미리 채워 새 탭으로 연다(제목 '검수 결과 YYYY-MM-DD N줄', 라벨 review, 본문 = CSV 울타리).
 * 사용자는 '이슈 만들기'만 누르면 끝 — scripts/review_inbox.py 가 이슈를 읽어 반영하고 닫는다.
 * 주소가 길면(약 7,000자) 여러 이슈로 나눠 순서대로(1/3, 2/3 …), 올린 줄은 이 브라우저에 '올림' 표시(다시 안 올림).
 * 순수 부분은 tests/js/review_upload.test.mjs.
 */
import { DETAIL_CELL, OUT_HEADER, csvLine, verdictSig } from './review_data.js';

export { verdictSig };
export const REVIEW_ISSUE_BASE = 'https://github.com/leegmyung/gigle-research/issues/new';
export const UPLOAD_LABEL = 'review';
export const MAX_URL = 7000;          // GitHub·브라우저 주소 길이 한도(약 8KB)보다 여유 있게
export const PRIVACY_NOTE = '공개 저장소 이슈로 올라가요 — 메모에 개인정보는 적지 마세요';
const UP_KEY = 'gr_review_uploaded_v1';
const TITLE_ROOM = ' (99/99)';        // 나눌 때 제목에 붙을 순서 자리 — 미리 셈에 넣는다
const FOOT = "_#/review '검수 결과 올리기'로 만든 이슈예요 — scripts/review_inbox.py 가 읽어 반영하고 닫아요._";

/** '검수 결과 2026-11-29 5줄' (+ ' (2/3)') */
export function issueTitle(day, n, part = 1, total = 1) {
  return `검수 결과 ${day} ${n}줄${total > 1 ? ` (${part}/${total})` : ''}`;
}

function issueBody(lines, day, part, total) {
  const head = `#/review 검수 결과 ${day} · ${lines.length}줄${total > 1 ? ` (${part}/${total})` : ''}`;
  return [head, '', '```csv', OUT_HEADER, ...lines, '```', '', FOOT].join('\n');
}

function issueUrl(title, body) {
  const q = new URLSearchParams({ labels: UPLOAD_LABEL, title, body });
  return `${REVIEW_ISSUE_BASE}?${q.toString()}`;
}

/** 한 줄만으로도 넘치면 근거 문장(detail)을 비운다 — 반영에는 팀·이유·판정·지문이면 충분 */
function fitLine(entry, day, maxLen) {
  const line = csvLine(entry.cells);
  if (issueUrl(issueTitle(day, 1) + TITLE_ROOM, issueBody([line], day, 99, 99)).length <= maxLen) return line;
  const cells = [...entry.cells];
  cells[DETAIL_CELL] = '';
  return csvLine(cells);
}

/**
 * 올릴 줄 → 이슈 묶음 [{url, title, keys:[{key, sig}]}] — 주소마다 maxLen 이하, 나눈 이슈마다 머리글.
 * @param {Array<{key:string, sig:string, cells:Array<string>}>} entries
 */
export function planUploads(entries, { day = '', maxLen = MAX_URL } = {}) {
  const chunks = [];
  let cur = [];
  for (const e of entries || []) {
    const line = fitLine(e, day, maxLen);
    const next = [...cur, { e, line }];
    const probe = issueUrl(issueTitle(day, next.length) + TITLE_ROOM, issueBody(next.map(x => x.line), day, 99, 99));
    if (cur.length && probe.length > maxLen) {
      chunks.push(cur);
      cur = [{ e, line }];
    } else cur = next;
  }
  if (cur.length) chunks.push(cur);
  return chunks.map((c, i) => {
    const title = issueTitle(day, c.length, i + 1, chunks.length);
    return { title, url: issueUrl(title, issueBody(c.map(x => x.line), day, i + 1, chunks.length)), keys: c.map(x => ({ key: x.e.key, sig: x.e.sig })) };
  });
}

function store(storage) {
  if (storage) return storage;
  try { return globalThis.localStorage || null; } catch (_) { return null; }
}

/** 올린 줄 {키: 판정 지문} — 저장소가 막혔으면 {} */
export function readUploaded(storage) {
  try {
    const obj = JSON.parse(store(storage)?.getItem(UP_KEY) || '{}');
    return obj && typeof obj === 'object' && !Array.isArray(obj) ? obj : {};
  } catch (_) {
    return {};
  }
}

/** 올린 줄 표시를 더해 새 표를 돌려줌 — 저장이 막혀도 표는 돌려줌 */
export function markUploaded(items, storage) {
  const next = { ...readUploaded(storage) };
  for (const it of items || []) next[it.key] = it.sig;
  try { store(storage)?.setItem(UP_KEY, JSON.stringify(next)); } catch (_) { /* 사생활 보호 창 등 */ }
  return next;
}

export function clearUploaded(storage) {
  try { store(storage)?.removeItem(UP_KEY); } catch (_) { /* 막힘 */ }
}

/** 아직 안 올린 줄 — 올린 뒤 판정·메모를 바꾼 줄은 다시 올린다 */
export function pendingEntries(entries, uploaded) {
  return (entries || []).filter(e => uploaded?.[e.key] !== e.sig);
}
