// 도시 지도 옆 목록 패널(components/place_panel.js) — 공연 묶기 · 고른 지역 맨 위 + 가까운 지역 아래 · 이름 = 링크 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  groupGigs, gigDateLabel, panelHtml, resolveAreas, splitGigs, tabCounts,
} from '../../docs/app/components/place_panel.js';
import { sidoCodeOfDistrict } from '../../docs/app/components/district_layer.js';

const ROWS = [
  { signal_date: '2026-12-01', venue: 'Club FF', team_key: 'a', display_name: '팀A' },
  { signal_date: '2026-12-01', venue: 'Club FF', team_key: 'b', display_name: '팀B' },
  { signal_date: '2026-12-03', venue: '롤링홀', team_key: 'c', display_name: '팀C' },
  { signal_date: '2026-11-20', venue: 'Club FF', team_key: 'd', display_name: '<팀D>' },
  { signal_date: '2026-12-02', venue: '먼 곳', team_key: 'e', display_name: '팀E' },
];
const ASOF = '2026-11-29';

test('공연 묶기: 같은 날·같은 공연장 = 한 줄, 팀은 그 안에', () => {
  const g = groupGigs(ROWS);
  assert.equal(g.length, 4);
  const ff = g.find(x => x.date === '2026-12-01');
  assert.deepEqual(ff.teams.map(t => t.key), ['a', 'b']);
});

test('다가오는(오늘부터 30일, 날짜순) · 최근(지난 60일, 최근 먼저)', () => {
  const { upcoming, recent } = splitGigs(groupGigs(ROWS), ASOF);
  assert.deepEqual(upcoming.map(g => g.date), ['2026-12-01', '2026-12-02', '2026-12-03']);
  assert.deepEqual(recent.map(g => g.date), ['2026-11-20']);
});

test('날짜 이름표: 12.01 (화)', () => {
  assert.equal(gigDateLabel('2026-12-01'), '12.01 (화)');
  assert.equal(gigDateLabel('2026-11-29'), '11.29 (일)');
});

test('가까운 지역: 같은 시의 구 · 같은 시·도 · 다른 시·도(경계 파일을 더 받아서)', async () => {
  const sq = (x, y, s) => [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]];
  const seoul = {
    code: 'KR-11', name: '서울',
    districts: [
      { code: '11440', name: '마포', full: '마포구', bbox: [126.9, 37.5, 127.0, 37.6], rings: [sq(126.9, 37.5, 0.1)], near: [['11410', '서대문구'], ['41281', '고양시']] },
      { code: '11410', name: '서대문', full: '서대문구', bbox: [127.0, 37.5, 127.1, 37.6], rings: [sq(127.0, 37.5, 0.1)], near: [['11440', '마포구']] },
    ],
  };
  const gyeonggi = { code: 'KR-41', name: '경기', districts: [{ code: '41281', name: '고양', full: '고양시', bbox: [126.9, 37.6, 127.0, 37.7], rings: [sq(126.9, 37.6, 0.1)] }] };
  const venues = [
    { name: 'Club FF', lat: 37.55, lon: 126.95 }, { name: '롤링홀', lat: 37.55, lon: 126.96 },
    { name: '신촌 클럽', lat: 37.55, lon: 127.05 }, { name: '고양 홀', lat: 37.65, lon: 126.95 },
  ];
  const byVenue = new Map([['Club FF', '마포구'], ['롤링홀', '마포구'], ['신촌 클럽', '서대문구']]);
  const load = code => Promise.resolve(code === 'KR-41' ? gyeonggi : null);
  const areas = await resolveAreas({ sido: '서울', district: '마포구', sub: null, sg: seoul, byVenue, bySub: new Map() }, venues, load);
  assert.equal(areas.primary.label, '마포구');
  assert.deepEqual([...areas.primary.venues].sort(), ['Club FF', '롤링홀']);
  assert.deepEqual(areas.neighbors.map(n => n.label), ['서대문구', '경기 고양시']);
  assert.deepEqual([...areas.neighbors[1].venues], ['고양 홀']);
  const whole = await resolveAreas({ sido: '서울', district: null, sub: null, sg: seoul, byVenue, bySub: new Map() }, venues, load);
  assert.equal(whole.primary.label, '서울');
  assert.equal(whole.primary.venues.size, 3);
  assert.deepEqual(whole.neighbors, []);
});

test('구 코드 → 시·도 코드 (통합 전남광주 코드는 광주 5구만 광주)', () => {
  assert.equal(sidoCodeOfDistrict('41281'), 'KR-41');
  assert.equal(sidoCodeOfDistrict('12330'), 'KR-29');
  assert.equal(sidoCodeOfDistrict('12110'), 'KR-46');
  assert.equal(sidoCodeOfDistrict('51110'), 'KR-42');
  assert.equal(sidoCodeOfDistrict('36110'), 'KR-50');
  assert.equal(sidoCodeOfDistrict('99999'), null);
});

const AREAS = {
  primary: { key: '마포구', label: '마포구', venues: new Set(['Club FF', '롤링홀']) },
  neighbors: [{ key: '11410', label: '서대문구', venues: new Set(['먼 곳']) }],
};
const VENUE_INFO = new Map([
  ['Club FF', { name: 'Club FF', tier: 'S', type: '라이브클럽', nights12: 166 }],
  ['롤링홀', { name: '롤링홀', tier: 'M', type: '라이브클럽', nights12: 125 }],
  ['먼 곳', { name: '먼 곳', tier: '', type: '', nights12: 3 }],
]);
const CAND = new Map([['b', { rank: 11 }]]);

test('패널: 맨 위 한 줄 요약 · 탭 3개(숫자) · 고른 지역이 먼저, 가까운 지역은 아래', () => {
  const gigs = splitGigs(groupGigs(ROWS), ASOF);
  const html = panelHtml({ areas: AREAS, tab: 'upcoming', gigs, venueInfo: VENUE_INFO, candRank: CAND });
  assert.match(html, /이번 달 볼 만한 공연 <strong>2<\/strong>건/);
  assert.match(html, /우리 후보 <strong>1<\/strong>팀 출연/);
  assert.match(html, /data-pp-tab="upcoming"[^>]*aria-selected="true"[^>]*>다가오는 공연 <span[^>]*>2</);
  assert.match(html, /data-pp-tab="recent"[^>]*>최근 공연 <span[^>]*>1</);
  assert.match(html, /data-pp-tab="venues"[^>]*>공연장 <span[^>]*>2</);
  assert.ok(html.indexOf('마포구') < html.indexOf('가까운 지역'));
  assert.ok(html.indexOf('가까운 지역') < html.indexOf('먼 곳'));
});

test('이름 = 링크: 공연장·팀 이름 자체가 링크, 옆에 단추·아이콘 없음 · 우리 후보는 작은 #순위', () => {
  const gigs = splitGigs(groupGigs(ROWS), ASOF);
  const html = panelHtml({ areas: AREAS, tab: 'upcoming', gigs, venueInfo: VENUE_INFO, candRank: CAND });
  assert.match(html, /<a class="pp-link pp-venue" href="#\/venue\/Club%20FF">Club FF<\/a>/);
  assert.match(html, /<a class="pp-link" href="#\/team\/b">팀B<\/a><span class="pp-rank"[^>]*>#11<\/span>/);
  assert.doesNotMatch(html, /▶|보기 →|class="btn/);
  assert.match(html, /data-pv="Club FF"/);   // 줄에 올리면 지도 점 강조
});

test('공연장 탭: 크기는 소형·중형 말로, 최근 12개월 공연 날짜 · 이름표 escape', () => {
  const gigs = splitGigs(groupGigs(ROWS), ASOF);
  const html = panelHtml({ areas: AREAS, tab: 'venues', gigs, venueInfo: VENUE_INFO, candRank: CAND });
  assert.match(html, /소형 · 라이브클럽 · 최근 12개월 166일/);
  assert.match(html, /중형/);
  assert.doesNotMatch(html, /체급|크기 S/);
  const recent = panelHtml({ areas: AREAS, tab: 'recent', gigs, venueInfo: VENUE_INFO, candRank: CAND });
  assert.match(recent, /&lt;팀D&gt;/);
});

test('비어 있으면 해요체 안내, 숫자 0 탭은 흐리게', () => {
  const empty = { primary: { key: 'x', label: '어딘가', venues: new Set() }, neighbors: [] };
  const html = panelHtml({ areas: empty, tab: 'upcoming', gigs: { upcoming: [], recent: [] }, venueInfo: new Map(), candRank: new Map() });
  assert.match(html, /앞으로 30일 안에 잡힌 공연 기록이 없어요/);
  assert.match(html, /data-pp-tab="recent"[^>]*aria-disabled="true"/);
  assert.doesNotMatch(html, /습니다/);
  assert.deepEqual(tabCounts(empty, { upcoming: [], recent: [] }), { upcoming: 0, recent: 0, venues: 0 });
});
