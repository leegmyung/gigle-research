// 지도용 가벼운 공연장 프로필(venue_profiles map_only) 화면 표시 — '공연 0일' 대신 '대형 공연 N일'/'예정 공연 N일', 인디 숫자는 '—' (2026-11-29, node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isMapOnly, mapOnlyNightsText, indieOr, mapOnlyNote, mapOnlyFields, DASH } from '../../docs/app/venue_map_only.js';
import { headKpiHtml } from '../../docs/app/venue_overview.js';
import { panelHtml } from '../../docs/app/components/place_panel.js';

const MAJOR = { map_only: 'kopis_major', nights: 0, major_nights: 12, major_upcoming_nights: 2, upcoming_nights: 0,
  discovery: { score: null, nights_12m: 0 }, first_timer_share_1y: null, later_winners_total: 0, scene: 'mainstream' };
const SOON = { map_only: 'upcoming_only', nights: 0, upcoming_nights: 3, major_nights: 0, major_upcoming_nights: 0,
  discovery: { score: null, nights_12m: 0 } };
const NORMAL = { nights: 40, upcoming_nights: 1, discovery: { score: 41.2, nights_12m: 30 }, first_timer_share_1y: 0.3, later_winners_total: 4 };

test('map_only 판정', () => {
  assert.equal(isMapOnly(MAJOR), true);
  assert.equal(isMapOnly(SOON), true);
  assert.equal(isMapOnly(NORMAL), false);
  assert.equal(isMapOnly(null), false);
});

test('공연 날짜 글: 대형 공연 N일(+예정) / 예정 공연 N일 / 일반은 빈 글', () => {
  assert.equal(mapOnlyNightsText(MAJOR), '대형 공연 12일 · 예정 2일');
  assert.equal(mapOnlyNightsText({ ...MAJOR, major_upcoming_nights: 0 }), '대형 공연 12일');
  assert.equal(mapOnlyNightsText(SOON), '예정 공연 3일');
  assert.equal(mapOnlyNightsText(NORMAL), '');
});

test('인디 숫자 칸은 map_only 면 —, 아니면 그대로', () => {
  assert.equal(indieOr(MAJOR, '<strong>0팀</strong>'), DASH);
  assert.equal(indieOr(NORMAL, '<strong>4팀</strong>'), '<strong>4팀</strong>');
  assert.match(mapOnlyNote(MAJOR), /대형 공연/);
  assert.match(mapOnlyNote(SOON), /예정/);
  assert.equal(mapOnlyNote(NORMAL), '');
});

test('공연장 머리 숫자: map_only 면 0일 대신 대형 공연 N일, 발굴 주목도 —', () => {
  const html = headKpiHtml(MAJOR, { asOf: '2026-11-29' });
  assert.match(html, /대형 공연 12일/);
  assert.doesNotMatch(html, />0일</);
  assert.match(html, /—/);
  const soon = headKpiHtml(SOON, { asOf: '2026-11-29' });
  assert.match(soon, /예정 공연 3일/);
  assert.match(headKpiHtml(NORMAL, { asOf: '2026-11-29' }), /30일/);   // 일반 공연장은 그대로
});

// 2단계(2026-12-01): 도시 지도 '공연장' 탭은 없애고 공연장 목록(지도 보기)으로 — 가벼운 프로필 공연장도 그 링크의 수에 들어간다.
// '대형 공연 N일'·'예정 공연 N일' 글자는 공연장 목록(venues_list.js)이 그대로 쓴다(위 mapOnlyNightsText 시험).
test('도시 지도 패널: map_only 공연장도 이 지역 공연장 보기 수에 들어간다', () => {
  const areas = { primary: { key: 'x', label: '송파구', venues: new Set(['체육관', '새클럽', 'Club FF']) }, neighbors: [] };
  const venueInfo = new Map([
    ['체육관', { name: '체육관', tier: 'XL', type: '홀·공연장', nights12: 0, mapOnly: 'kopis_major', majorNights: 12, majorUpcoming: 2, upcoming: 0 }],
    ['새클럽', { name: '새클럽', tier: '', type: '', nights12: 0, mapOnly: 'upcoming_only', majorNights: 0, majorUpcoming: 0, upcoming: 3 }],
    ['Club FF', { name: 'Club FF', tier: 'S', type: '라이브클럽', nights12: 166 }],
  ]);
  const html = panelHtml({ areas, tab: 'venues', gigs: { upcoming: [], recent: [] }, venueInfo, candRank: new Map() });
  assert.match(html, /이 지역 공연장 보기 <span[^>]*>3</);
  assert.doesNotMatch(html, /최근 12개월 0일/);
});

test('지도 점 자료 칸(mapOnlyFields — city_page.mapVenues 가 씀): map_only·대형 공연·예정 공연', () => {
  assert.deepEqual(mapOnlyFields(MAJOR), { mapOnly: 'kopis_major', majorNights: 12, majorUpcoming: 2, upcoming: 0 });
  assert.deepEqual(mapOnlyFields(NORMAL), { mapOnly: '', majorNights: 0, majorUpcoming: 0, upcoming: 1 });
});
