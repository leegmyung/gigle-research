// 팀 공연 탭 '어디서 공연했나' (team_map.js) — 최근 2년 도시 분포 · 한 줄 요약 · 시·도 합계 · 지도 점 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spreadLine, teamCitySpread, teamMapVenues, teamSidoCounts } from '../../docs/app/team_map.js';
import { venueMetaFromIndex } from '../../docs/app/venue_tiers.js';

const CITIES = new Map([['홍대A', '서울'], ['홍대B', '서울'], ['부산C', '부산'], ['대구D', '대구'], ['거제E', '거제']]);
const gig = (date, venue, acts = 2) => ({ date, venue, acts });

test('최근 2년 도시 분포: 같은 날 같은 공연장 1회, 예정·2년 전·도시 모름은 따로', () => {
  const acts = [gig('2026-11-01', '홍대A'), gig('2026-11-01', '홍대A'), gig('2026-10-01', '홍대B'), gig('2026-09-01', '부산C'),
    gig('2026-08-01', '대구D'), gig('2026-07-01', '부산C'), gig('2024-01-01', '부산C'), gig('2026-12-25', '홍대A'),
    gig('2026-06-01', '어딘가')];
  const s = teamCitySpread(acts, '2026-11-29', CITIES);
  assert.deepEqual(s.byCity, [{ city: '서울', n: 2 }, { city: '부산', n: 2 }, { city: '대구', n: 1 }]);
  assert.equal(s.total, 5);
  assert.equal(s.unknown, 1);
  assert.equal(s.seoulOnly, false);
});

test('한 줄 요약: 지방 공연이 있으면 도시별 + 활동 기반, 서울뿐이면 지도 대신 한 줄', () => {
  const mixed = teamCitySpread([gig('2026-11-01', '홍대A'), gig('2026-10-01', '홍대B'), gig('2026-09-01', '부산C')], '2026-11-29', CITIES);
  assert.equal(spreadLine(mixed, { home_city: '서울', base: 'seoul' }), '서울 2 · 부산 1 — 서울 기반');
  const seoul = teamCitySpread([gig('2026-11-01', '홍대A'), gig('2026-10-01', '홍대B')], '2026-11-29', CITIES);
  assert.equal(seoul.seoulOnly, true);
  assert.equal(spreadLine(seoul, { home_city: '서울', base: 'seoul' }), '최근 2년 공연 2회 모두 서울 — 서울 기반');
  const none = teamCitySpread([], '2026-11-29', CITIES);
  assert.equal(spreadLine(none, null), '최근 2년 도시를 아는 공연이 없습니다');
  const many = teamCitySpread(['홍대A', '부산C', '대구D', '거제E', '홍대B'].map((v, i) => gig(`2026-0${i + 1}-01`, v)), '2026-11-29', CITIES);
  assert.equal(spreadLine(many, { home_city: '부산', base: 'mixed', away_cities_2y: 3 }), '서울 2 · 거제 1 · 대구 1 · 부산 1 — 여러 도시 (4곳)');
});

test('시·도 합계(지도 색): 공연 수를 nights 칸에, 같은 도의 도시는 합침', () => {
  const s = teamCitySpread([gig('2026-11-01', '부산C'), gig('2026-10-01', '거제E'), gig('2026-09-01', '홍대A')], '2026-11-29', CITIES);
  const by = teamSidoCounts(s);
  assert.equal(by['부산'].nights, 1);
  assert.equal(by['경남'].nights, 1);
  assert.equal(by['서울'].nights, 1);
  assert.deepEqual(by['경남'].cities, ['거제']);
});

test('지도 점: 좌표 있는 공연장만, 크기 = 그 공연장 공연 수', () => {
  const coords = new Map([['홍대A', [37.55, 126.92]], ['부산C', [35.15, 129.06]]]);
  const pts = teamMapVenues([gig('2026-11-01', '홍대A'), gig('2026-10-01', '홍대A'), gig('2026-09-01', '부산C'), gig('2026-08-01', '대구D')],
    '2026-11-29', CITIES, coords);
  assert.deepEqual(pts.map(p => [p.name, p.city, p.nights12]), [['홍대A', '서울', 2], ['부산C', '부산', 1]]);
  assert.equal(pts[0].lat, 37.55);
});

test('작은 공연장 색인의 좌표(ll) → coords', () => {
  const m = venueMetaFromIndex({ venues: { 'Club FF': { city: '서울', tier: 'M', ll: [37.55, 126.92] }, 부산홀: { city: '부산' } } });
  assert.deepEqual(m.coords.get('Club FF'), [37.55, 126.92]);
  assert.equal(m.coords.has('부산홀'), false);
});

test('공연 탭 칸: 지방 공연이 있으면 한 줄 + 지도 자리, 서울뿐이면 한 줄만(빈 지도 금지)', async () => {
  const { renderGigBlockHtml } = await import('../../docs/app/views/team_gigs.js');
  const base = { teamKey: 't', asOf: '2026-11-29', venueMeta: { tiers: null, cities: CITIES, coords: new Map() },
    lineupMap: null, upcomingList: [], timeline: [] };
  const mixed = renderGigBlockHtml({ ...base, gigActs: [gig('2026-11-01', '홍대A'), gig('2026-09-01', '부산C')],
    teamCity: { home_city: '서울', base: 'seoul' } });
  assert.match(mixed, /어디서 공연했나/);
  assert.match(mixed, /서울 1 · 부산 1 — 서울 기반/);
  assert.match(mixed, /data-team-gig-map/);
  const seoul = renderGigBlockHtml({ ...base, gigActs: [gig('2026-11-01', '홍대A')], teamCity: { home_city: '서울', base: 'seoul' } });
  assert.match(seoul, /최근 2년 공연 1회 모두 서울/);
  assert.doesNotMatch(seoul, /data-team-gig-map/);
});
