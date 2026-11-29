/**
 * 지도용 가벼운 공연장 프로필(venue_profiles.json map_only — scripts/venue_profiles.add_map_only, 2026-11-29) 화면 표시.
 * kopis_major = KOPIS 대형 공연만 있는 곳, upcoming_only = 앞으로 공연만 있는 곳. 인디 숫자(공연 날짜·첫 출연·발굴 주목도·
 * 수상 전 팀)는 0·빈칸이라 '공연 0일'로 보이지 않게 '대형 공연 N일'/'예정 공연 N일'로 쓰고 인디 칸은 '—'. 순수 함수 (tests/js/venue_map_only.test.mjs).
 */
export const DASH = '—';

const num = x => Number(x) || 0;
const fmt = n => num(n).toLocaleString('ko-KR');

/** map_only 프로필인지 (지도 점 자료의 mapOnly 칸도 받음) */
export const isMapOnly = p => Boolean(p?.map_only || p?.mapOnly);

/** '대형 공연 12일 · 예정 2일' / '예정 공연 3일' / 일반 프로필이면 '' */
export function mapOnlyNightsText(p) {
  const kind = p?.map_only || p?.mapOnly;
  if (kind === 'kopis_major') {
    const ahead = num(p.major_upcoming_nights ?? p.majorUpcoming);
    return `대형 공연 ${fmt(p.major_nights ?? p.majorNights)}일${ahead ? ` · 예정 ${fmt(ahead)}일` : ''}`;
  }
  if (kind === 'upcoming_only') return `예정 공연 ${fmt(p.upcoming_nights ?? p.upcoming)}일`;
  return '';
}

/** 인디 숫자 칸: map_only 면 '—', 아니면 html 그대로 */
export const indieOr = (p, html) => (isMapOnly(p) ? DASH : html);

/** 인디 칸 대신 보여 줄 한 줄 설명 (일반 프로필이면 '') */
export function mapOnlyNote(p) {
  const kind = p?.map_only || p?.mapOnly;
  if (kind === 'kopis_major') return 'KOPIS 대형 공연만 있는 곳이라 인디 숫자(첫 무대 신인·발굴 주목도 등)는 세지 않아요.';
  if (kind === 'upcoming_only') return '아직 예정 공연만 있는 곳이라 지난 공연 숫자가 없어요.';
  return '';
}

/** venue_profiles 한 곳 → 지도 점 자료에 더할 칸 (views/city_page.js mapVenues) */
export function mapOnlyFields(p) {
  return {
    mapOnly: p?.map_only || '',
    majorNights: num(p?.major_nights),
    majorUpcoming: num(p?.major_upcoming_nights),
    upcoming: num(p?.upcoming_nights),
  };
}
