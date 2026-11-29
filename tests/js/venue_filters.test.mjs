// 공연장 목록 필터 (docs/app/venue_filters.js) — 주소에 남는 필터 · 시·도→시·군·구 · '최근 업데이트 … · N시간 전' (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  VL_DEFAULTS, parseVenueFilters, venueFiltersToQs, districtIndex, placeOf, sidoOptions, guOptions, matchesPlace,
  agoText, updatedLine,
} from '../../docs/app/venue_filters.js';

test('주소 → 필터: 모르는 값은 기본값, 크기는 여러 개', () => {
  const f = parseVenueFilters('q=클럽&sido=서울&gu=마포구&size=S,M,ZZ&scope=all&vg=rock&up=1&sort=name&view=map');
  assert.equal(f.q, '클럽');
  assert.equal(f.sido, '서울');
  assert.equal(f.gu, '마포구');
  assert.deepEqual([...f.sizes], ['S', 'M']);
  assert.equal(f.scope, 'all');
  assert.equal(f.genre, 'rock');
  assert.equal(f.upcoming, true);
  assert.equal(f.sort, 'name');
  assert.equal(f.view, 'map');
  const d = parseVenueFilters('');
  assert.equal(d.scope, 'indie');
  assert.equal(d.sort, VL_DEFAULTS.sort);
  assert.equal(d.view, 'table');
  assert.equal(parseVenueFilters('sort=hack&view=x&scope=y').sort, VL_DEFAULTS.sort);
});

test('필터 → 주소: 기본값은 빼고 짧게, 다시 읽으면 같은 필터', () => {
  assert.equal(venueFiltersToQs(parseVenueFilters('')), '');
  const qs = venueFiltersToQs({ ...parseVenueFilters(''), q: '홍대 클럽', sido: '서울', gu: '마포구', sizes: new Set(['M', 'S']), upcoming: true });
  assert.equal(qs, 'q=%ED%99%8D%EB%8C%80+%ED%81%B4%EB%9F%BD&sido=%EC%84%9C%EC%9A%B8&gu=%EB%A7%88%ED%8F%AC%EA%B5%AC&size=S%2CM&up=1');
  const back = parseVenueFilters(qs);
  assert.equal(back.q, '홍대 클럽');
  assert.deepEqual([...back.sizes].sort(), ['M', 'S']);
  assert.equal(venueFiltersToQs({ ...parseVenueFilters(''), gu: '마포구' }), '', '시·도 없이 시·군·구만은 버림');
});

const ROWS = [
  { venue: '롤링홀', sido: '서울', district: '마포구' },
  { venue: '오방가르드', sido: '부산', district: '부산진구' },
];
const VENUES = [
  { name: '롤링홀', city: '서울' },
  { name: '오방가르드', city: '부산' },
  { name: '어딘가', city: '부산' },      // 구 자료 없음 → 시·도는 도시로
  { name: '모름', city: '' },
];

test('시·도 → 시·군·구: 구 자료가 없으면 도시로 시·도만, 둘 다 없으면 지역 모름', () => {
  const idx = districtIndex(ROWS);
  assert.deepEqual(placeOf(VENUES[0], idx), { sido: '서울', gu: '마포구' });
  assert.deepEqual(placeOf(VENUES[2], idx), { sido: '부산', gu: '' });
  assert.deepEqual(placeOf(VENUES[3], idx), { sido: '', gu: '' });
  assert.deepEqual(sidoOptions(VENUES, idx), [{ value: '부산', n: 2 }, { value: '서울', n: 1 }, { value: '', n: 1 }]);
  assert.deepEqual(guOptions(VENUES, idx, '부산'), [{ value: '부산진구', n: 1 }, { value: '', n: 1 }]);
  assert.equal(matchesPlace(VENUES[1], idx, '부산', '부산진구'), true);
  assert.equal(matchesPlace(VENUES[2], idx, '부산', '부산진구'), false);
  assert.equal(matchesPlace(VENUES[2], idx, '부산', ''), true);
  assert.equal(matchesPlace(VENUES[0], idx, '', ''), true);
});

test("최근 업데이트 한 줄: 'N분 전 · N시간 전 · N일 전'", () => {
  const now = new Date('2026-11-29T17:20:00+09:00');
  assert.equal(agoText('2026-11-29T17:05:00+09:00', now), '15분 전');
  assert.equal(agoText('2026-11-29T14:14:52+09:00', now), '3시간 전');
  assert.equal(agoText('2026-11-27T09:00:00+09:00', now), '2일 전');
  assert.equal(agoText('2026-11-29T17:20:30+09:00', now), '방금');
  assert.equal(agoText('', now), '');
  assert.equal(updatedLine({ generated_at: '2026-11-29T14:14:52+09:00' }, now), '최근 업데이트 2026-11-29 14:14 · 3시간 전');
  assert.equal(updatedLine(null, now), '');
});

test('공연장 상세 출연 팀 표: 팀 이름 자체가 링크 — 옆에 사진·▶ 단추 없음 (2026-11-29 공연장 탭 정리)', async () => {
  const { venueTeamRowHtml } = await import('../../docs/app/views/venue_tables.js');
  const html = venueTeamRowHtml({ team_key: 'a', display_name: '에이', primary_genre: '록·밴드', gigs: 3, first_here: '2025-01-01', last_here: '2026-11-01' });
  assert.match(html, /<a href="#\/team\/a"><strong>에이<\/strong><\/a>/);
  assert.doesNotMatch(html, /<button/);
  assert.doesNotMatch(html, /class="[^"]*avatar/);
});
