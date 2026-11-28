/**
 * 팀 활동 기반 — team_cities.csv(scripts/city_profiles.py)의 base 칸으로 '지방 기반 팀' 을 가른다.
 * base = local(서울 밖 활동 도시에 최근 2년 2번 이상 · 40% 이상, 또는 3번 이상 · 서울보다 많음 · 동점 없음) · seoul · mixed(여러 도시·투어 모양) ·
 * foreign(해외 팀 — config/foreign_teams.json) · ''(도시 아는 공연 1번 이하 — 근거 부족). 발굴 '지방 씬' 필터·팀 화면 표시·도시 화면이 모두 이 판정을 쓴다.
 * 옛 파일(base 칸 없음)은 예전 규칙(활동 도시 ≠ 서울). 다른 앱 모듈을 부르지 않는다(node 검사: tests/js/team_base.test.mjs).
 */

const SEOUL = '서울';

/**
 * @param {{ home_city?: string, base?: string }|null|undefined} info appState.teamCitiesByTeam 한 줄
 * @returns {boolean}
 */
export function isLocalBase(info) {
  if (!info) return false;
  if (info.base === undefined) return Boolean(info.home_city) && info.home_city !== SEOUL;
  return info.base === 'local';
}

/**
 * 짧은 표시 문구 — '지방 기반 · 부산' · '서울 기반' · '여러 도시 (N곳)' · ''(근거 부족·자료 없음)
 * @param {{ home_city?: string, base?: string, away_cities_2y?: number }|null|undefined} info
 */
export function baseLabel(info) {
  if (!info) return '';
  if (info.base === undefined) return isLocalBase(info) ? `지방 기반 · ${info.home_city}` : '';
  if (info.base === 'local') return `지방 기반 · ${info.home_city}`;
  if (info.base === 'seoul') return '서울 기반';
  if (info.base === 'mixed') return `여러 도시 (${(Number(info.away_cities_2y) || 0) + 1}곳)`;
  if (info.base === 'foreign') return '해외 팀';
  return '';
}

/** 발굴 '지방 씬'은 후보 상위 몇 팀까지 볼지 — 지방 기반 팀은 상위 100 안에 적어(7팀) 300까지 본다(20팀) */
export const REGIONAL_DEPTH = 300;

/**
 * 프리셋 카드 숫자: 후보 목록 중 졸업(4단계) 아닌 지방 기반 팀 수
 * @param {Array<{team_key: string, home_city?: string}>} rows
 * @param {Map<string, object>} teamCities
 * @param {(key: string) => number|undefined} stageOf
 */
export function countLocalBase(rows, teamCities, stageOf) {
  return (rows || []).filter(r => stageOf(r.team_key) !== 4
    && isLocalBase(teamCities?.get(r.team_key) || (r.home_city !== undefined ? { home_city: r.home_city } : null))).length;
}

/**
 * '지방 씬' 도시 칩: 졸업 아닌 지방 기반 팀을 활동 도시별로 [[도시, 팀 수]] (많은 순, 같으면 가나다)
 * @param {Array<{team_key: string}>} rows
 * @param {Map<string, object>} teamCities
 * @param {(key: string) => number|undefined} stageOf
 */
export function localCityCounts(rows, teamCities, stageOf) {
  const counts = new Map();
  for (const r of rows || []) {
    const info = teamCities?.get(r.team_key);
    if (stageOf(r.team_key) === 4 || !isLocalBase(info)) continue;
    counts.set(info.home_city, (counts.get(info.home_city) || 0) + 1);
  }
  return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'ko'));
}

/**
 * 비교 화면 활동 도시 칩 옆 짧은 설명 — '지방 기반 · 최근 2년 25회 중 36%' · '여러 도시 (4곳) · 최근 2년 8회' · '해외 팀'
 * @param {{ home_city?: string, base?: string, nights_2y?: number, home_share_2y?: number|null, away_cities_2y?: number }|null} info
 */
export function cityChipNote(info) {
  if (!info) return '';
  const label = info.base === 'local' ? '지방 기반' : baseLabel(info);
  if (info.base === 'foreign') return label;
  if (info.base === '' || (!label && info.base !== undefined)) return '공연 기록 적음';
  const n = Number(info.nights_2y) || 0;
  if (!n) return label;
  const share = info.home_share_2y === null || info.home_share_2y === undefined ? null : Number(info.home_share_2y);
  if (info.base === 'mixed' || share === null) return `${label} · 최근 2년 ${n}회`;
  return `${label} · 최근 2년 ${n}회 중 ${Math.round(share * 100)}%`;
}
