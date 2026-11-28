/**
 * 출처 표시 줄 — KOPIS(공연예술통합전산망) 이용 조건: KOPIS 자료를 쓴 화면에는 출처를 밝힌다.
 * 공연장 화면(공연 목록 아래)·도시 화면(공연 수 근거 아래)에서 KOPIS 공연이 섞였을 때만 한 줄을 그린다.
 */
export const KOPIS_SOURCE = 'kopis';
export const KOPIS_CREDIT = '출처: (재)예술경영지원센터 공연예술통합전산망(www.kopis.or.kr)';

/**
 * @param {Iterable<string>|undefined} sources 화면에 쓴 공연 출처 코드들
 * @returns {string} KOPIS 가 있으면 출처 줄 HTML, 없으면 ''
 */
export function kopisCreditHtml(sources) {
  const has = sources ? [...sources].includes(KOPIS_SOURCE) : false;
  return has ? `<p class="small muted source-credit">${KOPIS_CREDIT}</p>` : '';
}

/**
 * 공연장 화면 공연 묶음 [{ teams: [{ source }] }] → 출처 코드 집합
 * @param {{ teams?: { source?: string }[] }[]|undefined} groups
 * @returns {Set<string>}
 */
export function showGroupSources(groups) {
  return new Set((groups || []).flatMap(g => (g.teams || []).map(t => t.source)).filter(Boolean));
}
