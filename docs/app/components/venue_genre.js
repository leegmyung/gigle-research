/**
 * 공연장 대표 장르 꼬리표·필터 (2026-11-29 '공연장마다 장르도 설정').
 * 자료: venue_profiles.json genres(1~2개)·genre_basis(근거) — scripts/venue_genres.py
 * 쓰는 곳: views/venues_list.js(필터·목록 줄·카드), views/venue.js(공연장 페이지 머리)
 */
export const UNKNOWN_GENRE = '__none';
const UNKNOWN_LABEL = '장르 모름';

const genresOf = v => (Array.isArray(v?.genres) ? v.genres.filter(Boolean) : []);

/** 필터 선택지 [{ value, label, n }] — 많은 순 → 이름 순, '장르 모름'은 맨 뒤 */
export function venueGenreOptions(list) {
  const counts = new Map();
  let unknown = 0;
  for (const v of list || []) {
    const gs = genresOf(v);
    if (!gs.length) unknown += 1;
    for (const g of gs) counts.set(g, (counts.get(g) || 0) + 1);
  }
  const opts = [...counts].map(([g, n]) => ({ value: g, label: g, n }))
    .sort((a, b) => b.n - a.n || a.label.localeCompare(b.label));
  return unknown ? [...opts, { value: UNKNOWN_GENRE, label: UNKNOWN_LABEL, n: unknown }] : opts;
}

/** 고른 장르에 맞는지 ('' = 전부, UNKNOWN_GENRE = 장르가 비어 있는 곳) */
export function matchesVenueGenre(v, genre) {
  if (!genre) return true;
  const gs = genresOf(v);
  return genre === UNKNOWN_GENRE ? !gs.length : gs.includes(genre);
}

/** 장르 꼬리표 — 장르마다 하나, 근거는 마우스를 올리면(title). 장르가 없으면 '' */
export function venueGenreTags(v, esc) {
  const gs = genresOf(v);
  if (!gs.length) return '';
  const why = esc(v.genre_basis || '');
  return gs.map(g => `<span class="venue-genre-tag" title="${why}">${esc(g)}</span>`).join('');
}
