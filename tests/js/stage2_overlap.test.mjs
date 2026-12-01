// 2단계 겹침 정리(2026-12-01, ia_audit.md 2-1 D1·D5·D6) — 같은 목록은 한 곳만 진짜, 나머지는 5줄 맛보기 + '모두 보기 →' 하나 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  GIGS_DEFAULTS, GIGS_PERIODS, GIGS_QS_KEYS, parseGigsQs, gigsQsString, gigsPeriodRange, buildGigRows, filterGigRows,
  hasActiveGigFilters, gigsHref,
} from '../../docs/app/gigs_filters.js';
import { PREVIEW_ROWS, seeAllHtml } from '../../docs/app/see_all.js';
import { soonStagesHtml } from '../../docs/app/views/venue_list_parts.js';
import { panelHtml, panelGigsHref, panelVenuesHref } from '../../docs/app/components/place_panel.js';
import { parseCityQs } from '../../docs/app/city_filters.js';

const ASOF = '2026-12-01';

test('공연 일정 주소에 공연장·페스티벌·도시·계정 표기 걸러보기가 남는다', () => {
  for (const k of ['venue', 'fest', 'city', 'acct']) assert.ok(GIGS_QS_KEYS.includes(k), k);
  const f = parseGigsQs('venue=Club FF&fest=gmf&city=전주&acct=1&period=d90');
  assert.equal(f.venue, 'Club FF');
  assert.equal(f.fest, 'gmf');
  assert.equal(f.city, '전주');
  assert.equal(f.acct, true);
  assert.equal(f.period, 'd90');
  assert.deepEqual(parseGigsQs(gigsQsString(f)), f);
  assert.equal(gigsQsString(GIGS_DEFAULTS), '');
  assert.equal(hasActiveGigFilters({ ...GIGS_DEFAULTS, venue: 'Club FF' }), true);
  assert.equal(hasActiveGigFilters({ ...GIGS_DEFAULTS, acct: true }), true);
});

test('기간에 90일이 있다 — 공연장 페이지·페스티벌 목록(앞으로 90일)에서 넘어와도 빠지는 줄이 없게', () => {
  assert.ok(GIGS_PERIODS.d90);
  assert.deepEqual(gigsPeriodRange('d90', ASOF), [ASOF, '2027-03-01']);
});

test('gigsHref: 기본값은 빼고 걸러보기만 붙은 #/gigs 주소', () => {
  assert.equal(gigsHref(), '#/gigs');
  assert.equal(gigsHref({ venue: 'Club FF', period: 'd90' }), '#/gigs?period=d90&venue=Club+FF');
  assert.equal(gigsHref({ city: '전주' }), `#/gigs?city=${encodeURIComponent('전주')}`);
  assert.equal(gigsHref({ kind: 'fest', period: 'd90' }), '#/gigs?period=d90&kind=fest');
});

const GIG_ROWS = [
  { signal_date: '2026-12-02', venue: 'Club FF', team_key: 'a', display_name: '에이' },
  { signal_date: '2026-12-03', venue: '@someplanner', team_key: 'b', display_name: '비' },
  { signal_date: '2026-12-04', venue: '전주 홀', team_key: 'c', display_name: '씨' },
];
const FEST = [{ name: '그랜드', festival: 'gmf', year: '2026', dates: ['2026-12-10'], venue: '올림픽공원', url: '', teams: [] }];
const ctx = {
  asOf: ASOF, venueInfo: new Map(), placeOf: () => ({ sido: '', gu: '' }), candRank: new Map(),
  cityOf: v => ({ 'Club FF': '서울', '전주 홀': '전주' }[v] || ''),
};
const ROWS = buildGigRows(GIG_ROWS, FEST);
const pick = f => filterGigRows(ROWS, { ...GIGS_DEFAULTS, ...f }, ctx).map(r => r.venue);

test('인스타 계정(@…)으로만 적힌 공연은 기본으로 숨기고, 켜면 보인다', () => {
  assert.deepEqual(pick({}), ['Club FF', '전주 홀', '올림픽공원']);
  assert.ok(pick({ acct: true }).includes('@someplanner'));
});

test('공연장·페스티벌·도시로 거르기', () => {
  assert.deepEqual(pick({ venue: 'Club FF' }), ['Club FF']);
  assert.deepEqual(pick({ fest: 'gmf' }), ['올림픽공원']);
  assert.deepEqual(pick({ city: '전주' }), ['전주 홀']);
});

test('모두 보기 링크: 화살표 하나 · 전체 수 · 글자 escape', () => {
  assert.equal(PREVIEW_ROWS, 5);
  const html = seeAllHtml('#/gigs?venue=a', '공연 일정에서 모두 보기', { total: 12, unit: '건' });
  assert.match(html, /<a class="see-all-link" href="#\/gigs\?venue=a">공연 일정에서 모두 보기 →<\/a>/);
  assert.match(html, /전체 12건/);
  assert.match(seeAllHtml('#/x', '<b>'), /&lt;b&gt;/);
  assert.equal(seeAllHtml('', 'x'), '');
});

const STAGE = (i) => ({
  signal_date: `2026-12-0${(i % 9) + 1}`, venue: `무대${i}`, hasCandidate: true, bestRank: i + 1, totalTeams: 3,
  candidateTeams: [{ team_key: `t${i}`, display_name: `팀${i}`, rank: i + 1 }],
});

test('공연장 목록의 후보 무대: 5줄 맛보기 + 공연 일정(우리 후보 출연만)에서 모두 보기', () => {
  const html = soonStagesHtml(Array.from({ length: 9 }, (_, i) => STAGE(i)));
  assert.equal((html.match(/data-label="날짜"/g) || []).length, 5);
  assert.match(html, /href="#\/gigs\?cand=1"/);
  assert.match(html, /모두 보기 →/);
  assert.doesNotMatch(html, /#\/scene/, '씬 지도 달력으로 보내지 않음');
});

const AREAS = { primary: { key: '마포구', label: '서울 마포구', venues: new Set(['Club FF']) }, neighbors: [] };
const PANEL = {
  areas: AREAS, tab: 'upcoming', asOf: ASOF,
  gigs: { upcoming: [{ date: '2026-12-02', venue: 'Club FF', teams: [] }], recent: [] },
  venueInfo: new Map([['Club FF', { name: 'Club FF', tier: 'S', scene: 'indie' }]]), candRank: new Map(),
  filters: { period: 'week', genre: '', size: '', scene: '', cand: true, sido: '서울', gu: '마포구' },
};

test('도시 지도 패널: 목록은 그대로 두고 지역·기간·후보가 걸린 공연 일정 모두 보기를 더한다', () => {
  const html = panelHtml(PANEL);
  assert.match(html, /data-pp-tab="upcoming"/, '다가오는 공연 목록은 그대로');
  const href = panelGigsHref({ tab: 'upcoming', filters: PANEL.filters });
  assert.equal(href, `#/gigs?period=week&sido=${encodeURIComponent('서울')}&gu=${encodeURIComponent('마포구')}&cand=1`);
  assert.ok(html.includes(href.replace(/&/g, '&amp;')));
  assert.match(panelGigsHref({ tab: 'recent', filters: { ...PANEL.filters, cand: false } }), /period=past60/);
});

test("도시 지도 '공연장' 탭은 없애고, 그 지역이 걸린 공연장 목록(지도 보기)으로 연다", () => {
  const html = panelHtml(PANEL);
  assert.doesNotMatch(html, /data-pp-tab="venues"/);
  const href = panelVenuesHref({ sido: '서울', gu: '마포구', size: 'S', scene: '' });
  assert.equal(href, `#/venues?sido=${encodeURIComponent('서울')}&gu=${encodeURIComponent('마포구')}&size=S&scope=all&view=map`);
  assert.match(html, /이 지역 공연장 보기/);
  assert.equal(panelVenuesHref({ sido: '부산', gu: '', size: '', scene: 'indie' }), `#/venues?sido=${encodeURIComponent('부산')}&view=map`);
});

test("옛 주소 #/cities?tab=venues 는 다가오는 공연 탭으로 연다 (저장한 링크가 안 깨지게)", () => {
  assert.equal(parseCityQs('sido=서울&tab=venues').tab, 'upcoming');
  assert.equal(parseCityQs('tab=recent').tab, 'recent');
});

test('공연 일정: 다른 화면에서 걸고 온 공연장·페스티벌·도시는 지울 수 있는 칩으로 보인다', async () => {
  const { pinnedFiltersHtml } = await import('../../docs/app/views/gigs_rows.js');
  assert.equal(pinnedFiltersHtml({ ...GIGS_DEFAULTS }, {}), '');
  const html = pinnedFiltersHtml({ ...GIGS_DEFAULTS, venue: 'Club FF', fest: 'gmf', city: '전<주' }, { venueName: v => `${v}!`, festName: k => `${k}?` });
  assert.match(html, /공연장: <strong>Club FF!</);
  assert.match(html, /페스티벌: <strong>gmf\?</);
  assert.match(html, /도시: <strong>전&lt;주</);
  assert.equal((html.match(/data-gg-unpin="(venue|fest|city)"/g) || []).length, 3);
  assert.match(html, /aria-label="공연장 조건 지우기"/);
});
