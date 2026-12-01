// 공연 일정 화면 #/gigs 필터·줄 만들기 (docs/app/gigs_filters.js) — node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  GIGS_DEFAULTS, GIGS_PERIODS, parseGigsQs, gigsQsString, gigsPeriodRange, buildGigRows, filterGigRows,
  sortGigRows, gigsCsv, placeOptions, hasActiveGigFilters, gigsEmptyText,
} from '../../docs/app/gigs_filters.js';
import { festivalItemsInRange, upcomingItems } from '../../docs/app/views/festival_rows.js';

const ASOF = '2026-12-01';

test('주소 → 필터: 모르는 값은 기본값, 시·군·구는 시·도가 있을 때만', () => {
  const f = parseGigsQs('period=week&sido=서울&gu=마포구&size=s&scene=indie&gg=록&kind=fest&cand=1&q=클럽');
  assert.deepEqual(f, { ...GIGS_DEFAULTS, period: 'week', sido: '서울', gu: '마포구', size: 'S', scene: 'indie', genre: '록', kind: 'fest', cand: true, q: '클럽' });
  const bad = parseGigsQs('period=year&gu=마포구&size=Z&scene=x&kind=all&cand=yes');
  assert.deepEqual(bad, { ...GIGS_DEFAULTS });
  assert.equal(parseGigsQs('?period=today').period, 'today');
});

test('필터 → 주소: 기본값은 빼고, 읽으면 같은 필터', () => {
  assert.equal(gigsQsString(GIGS_DEFAULTS), '');
  const f = { ...GIGS_DEFAULTS, period: 'past60', sido: '부산', gu: '수영구', cand: true, q: ' 바다 ', kind: 'gig', genre: '포크' };
  const qs = gigsQsString(f);
  assert.deepEqual(parseGigsQs(qs), { ...f, q: '바다' });
  assert.equal(gigsQsString({ ...GIGS_DEFAULTS, gu: '마포구' }), '', '시·도 없는 구는 버림');
});

test('기간: 오늘·이번 주·이번 달·30일·지난 60일', () => {
  assert.deepEqual(Object.keys(GIGS_PERIODS), ['today', 'week', 'month', 'd30', 'd90', 'past60']);   // d90 = 2단계(다른 화면 90일 목록에서 넘어올 때)
  assert.equal(GIGS_DEFAULTS.period, 'd30');
  assert.deepEqual(gigsPeriodRange('today', ASOF), [ASOF, ASOF]);
  assert.deepEqual(gigsPeriodRange('week', ASOF), [ASOF, '2026-12-07']);
  assert.deepEqual(gigsPeriodRange('month', '2026-02-10'), ['2026-02-10', '2026-02-28']);
  assert.deepEqual(gigsPeriodRange('d30', ASOF), [ASOF, '2026-12-31']);
  assert.deepEqual(gigsPeriodRange('past60', ASOF), ['2026-10-02', '2026-11-30']);
  assert.deepEqual(gigsPeriodRange('nope', ASOF), gigsPeriodRange('d30', ASOF));
});

const GIG_ROWS = [
  { signal_date: '2026-12-01', venue: '클럽 빵', team_key: 'a', display_name: '에이', primary_genre: '록' },
  { signal_date: '2026-12-01', venue: '클럽 빵', team_key: 'b', display_name: '비', primary_genre: '포크' },
  { signal_date: '2026-12-01', venue: '클럽 빵', team_key: 'b', display_name: '비', primary_genre: '포크' },
  { signal_date: '2026-12-05', venue: '부산 바다홀', team_key: 'c', display_name: '씨', primary_genre: '팝' },
  { signal_date: '2026-11-20', venue: '클럽 빵', team_key: 'c', display_name: '씨', primary_genre: '팝' },
  { signal_date: '2026-12-03', venue: '공연장 미정', team_key: 'd', display_name: '디', primary_genre: '' },
];
const FEST_ITEMS = [
  { name: '겨울 페스타', festival: 'winter', year: '2026', dates: ['2026-12-10', '2026-12-11'], venue: '올림픽공원', url: '', teams: [{ team_key: 'a', name: '에이' }, { team_key: 'z', name: '제트' }] },
];

test('줄 만들기: 같은 날·같은 공연장은 한 줄, 같은 팀 한 번, 공연장 미정은 뺌, 페스티벌은 종류 fest', () => {
  const rows = buildGigRows(GIG_ROWS, FEST_ITEMS);
  const gigs = rows.filter(r => r.kind === 'gig');
  assert.equal(gigs.length, 3);
  const bbang = gigs.find(r => r.date === '2026-12-01');
  assert.deepEqual(bbang.teams.map(t => t.key), ['a', 'b']);
  assert.equal(bbang.end, '2026-12-01');
  const fest = rows.find(r => r.kind === 'fest');
  assert.equal(fest.date, '2026-12-10');
  assert.equal(fest.end, '2026-12-11');
  assert.equal(fest.name, '겨울 페스타');
  assert.equal(fest.festival, 'winter');
  assert.equal(fest.teams.find(t => t.key === 'a').genre, '록', '페스티벌 팀 장르는 공연 기록의 장르로 채움');
});

const venueInfo = new Map([['클럽 빵', { tier: 'S', scene: 'indie' }], ['부산 바다홀', { tier: 'M', scene: 'mainstream' }]]);
const places = new Map([['클럽 빵', { sido: '서울', gu: '마포구' }], ['부산 바다홀', { sido: '부산', gu: '수영구' }], ['올림픽공원', { sido: '서울', gu: '송파구' }]]);
const ctx = { asOf: ASOF, venueInfo, placeOf: name => places.get(name) || { sido: '', gu: '' }, candRank: new Map([['c', { rank: 7 }]]) };
const ROWS = buildGigRows(GIG_ROWS, FEST_ITEMS);

test('거르기: 기간·종류·지역·크기·인디/대형·장르·후보·검색어', () => {
  const pick = f => filterGigRows(ROWS, { ...GIGS_DEFAULTS, ...f }, ctx).map(r => `${r.date}|${r.venue}`);
  assert.equal(pick({}).length, 3, '기본 30일 = 오늘부터 (지난 공연 빼고)');
  assert.deepEqual(pick({ period: 'today' }), ['2026-12-01|클럽 빵']);
  assert.deepEqual(pick({ period: 'past60' }), ['2026-11-20|클럽 빵']);
  assert.deepEqual(pick({ kind: 'fest' }), ['2026-12-10|올림픽공원']);
  assert.equal(pick({ kind: 'gig' }).length, 2);
  assert.deepEqual(pick({ sido: '부산' }), ['2026-12-05|부산 바다홀']);
  assert.deepEqual(pick({ sido: '서울', gu: '송파구' }), ['2026-12-10|올림픽공원']);
  assert.deepEqual(pick({ size: 'M' }), ['2026-12-05|부산 바다홀']);
  assert.deepEqual(pick({ scene: 'indie' }), ['2026-12-01|클럽 빵']);
  assert.deepEqual(pick({ genre: '포크' }), ['2026-12-01|클럽 빵']);
  assert.deepEqual(pick({ cand: true }), ['2026-12-05|부산 바다홀']);
  assert.deepEqual(pick({ q: '제트' }), ['2026-12-10|올림픽공원'], '팀 이름으로 찾기');
  assert.deepEqual(pick({ q: '바다' }), ['2026-12-05|부산 바다홀'], '공연장 이름으로 찾기');
  assert.deepEqual(pick({ q: '겨울' }), ['2026-12-10|올림픽공원'], '페스티벌 이름으로 찾기');
});

test('여러 날 페스티벌은 기간에 걸치기만 해도 나온다', () => {
  const rows = buildGigRows([], [{ ...FEST_ITEMS[0], dates: ['2026-11-30', '2026-12-02'] }]);
  assert.equal(filterGigRows(rows, { ...GIGS_DEFAULTS, period: 'today' }, ctx).length, 1);
  assert.equal(filterGigRows(rows, { ...GIGS_DEFAULTS, period: 'past60' }, ctx).length, 1);
});

test('정렬: 다가오는 기간은 가까운 날 먼저, 지난 공연은 최근 먼저', () => {
  const up = sortGigRows(filterGigRows(ROWS, GIGS_DEFAULTS, ctx), 'd30').map(r => r.date);
  assert.deepEqual(up, ['2026-12-01', '2026-12-05', '2026-12-10']);
  const twoPast = buildGigRows([...GIG_ROWS, { signal_date: '2026-11-25', venue: '클럽 빵', team_key: 'a', display_name: '에이' }], []);
  const past = sortGigRows(filterGigRows(twoPast, { ...GIGS_DEFAULTS, period: 'past60' }, ctx), 'past60').map(r => r.date);
  assert.deepEqual(past, ['2026-11-25', '2026-11-20']);
});

test('지역 고르기 목록: 공연 많은 시·도 먼저, 시·군·구는 고른 시·도 안에서', () => {
  const opts = placeOptions(ROWS, ctx.placeOf, '');
  assert.deepEqual(opts.sidos.map(o => o.value), ['서울', '부산']);
  assert.deepEqual(opts.gus, []);
  const seoul = placeOptions(ROWS, ctx.placeOf, '서울');
  assert.deepEqual(seoul.gus.map(o => [o.value, o.n]), [['마포구', 2], ['송파구', 1]]);
});

test('CSV: 날짜·상태·종류·이름·지역·출연 팀(후보 순위)', () => {
  const rows = sortGigRows(filterGigRows(ROWS, GIGS_DEFAULTS, ctx), 'd30');
  const { headers, body } = gigsCsv(rows, ctx);
  assert.deepEqual(headers, ['날짜', '상태', '종류', '공연장·페스티벌', '지역', '출연 팀']);
  assert.deepEqual(body[0], ['2026-12-01', '오늘', '공연', '클럽 빵', '서울 마포구', '에이 · 비']);
  assert.deepEqual(body[1], ['2026-12-05', '예정', '공연', '부산 바다홀', '부산 수영구', '씨(#7)']);
  assert.equal(body[2][0], '2026-12-10~2026-12-11');
  assert.equal(body[2][2], '페스티벌');
});

test('초기화 단추·빈 목록 안내', () => {
  assert.equal(hasActiveGigFilters(GIGS_DEFAULTS), false);
  assert.equal(hasActiveGigFilters({ ...GIGS_DEFAULTS, period: 'week' }), true);
  assert.equal(hasActiveGigFilters({ ...GIGS_DEFAULTS, q: '빵' }), true);
  assert.match(gigsEmptyText({ ...GIGS_DEFAULTS, period: 'today' }), /오늘/);
  assert.match(gigsEmptyText({ ...GIGS_DEFAULTS, period: 'past60' }), /지난 60일/);
  assert.match(gigsEmptyText(GIGS_DEFAULTS), /요\./);
});

test('페스티벌 회차 범위 고르기 — 다가오는 페스티벌(upcomingItems)도 같은 함수를 쓴다', () => {
  const fp = {
    festivals: { w: { label: '겨울', editions: { 2026: { days: ['2026-11-01'], venue: 'A', teams: [] }, 2027: { days: ['2026-12-20'], venue: 'B', teams: [] } } } },
    catalog: [{ name: '봄', festival: null, editions: { 2026: { dates: ['2026-10-15'], venue: 'C', url: 'u' } } }],
  };
  const past = festivalItemsInRange(fp, '2026-10-02', '2026-11-30').map(x => x.name);
  assert.deepEqual(past, ['봄', '겨울']);
  assert.deepEqual(upcomingItems(fp, ASOF, 90).map(x => x.venue), ['B']);
});
