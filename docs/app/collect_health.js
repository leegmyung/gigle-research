/**
 * 수집 현황 판정 규칙 (db.js computeDataHealth · views/quality.js 같이 씀) — DOM·DuckDB 없이 node 로 검사(tests/js/collect_health.test.mjs).
 * - 0건 경고: 공연·기사·발매 표인데 행이 0개. 단, 수집기가 '잘 돌았는데 새 행이 없음'(ran)을 남긴 날은 정상
 *   (상상마당·지역 공연·KOPIS 등은 새 행만 쓰므로 조용한 날엔 0개 — 2026-11-30 오경고, docs/collect_alert_2026-12-01.md).
 * - 급감: prev_rows(최근 7일 평소 하루치 중앙값, scripts/build_site_data.py)가 20 이상인데 30% 미만.
 *   새 글만 받는 수집기는 build_site_data 가 prev_rows 를 비워 두어 여기서 판정하지 않는다.
 */
export const DROP_CHECK_TABLES = new Set(['raw_kr_gig', 'raw_press', 'raw_kr_release']);
const DROP_MIN_PREV = 20;
const DROP_RATIO = 0.3;

export function isRunDropped(r) {
  if (!r || r.prev_rows === null || r.prev_rows === undefined) return false;
  const prev = Number(r.prev_rows);
  const cur = Number(r.rows);
  return DROP_CHECK_TABLES.has(String(r.table || '')) && prev >= DROP_MIN_PREV && cur < prev * DROP_RATIO;
}

/** 공연·기사·발매 표의 0건이 경고감인지 (잘 돈 실행의 '새 행 0개'는 아님) */
export function isRunZeroAlarm(r) {
  if (!r || r.ran) return false;
  return DROP_CHECK_TABLES.has(String(r.table || '')) && Number(r.rows) === 0;
}
