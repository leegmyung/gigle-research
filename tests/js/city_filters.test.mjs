// 도시 지도 목록 필터·주소 상태(docs/app/city_filters.js) — #/cities?sido=&gu=&sub=&tab=&period=… 새로고침·공유해도 같은 화면 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  CITY_QS_KEYS, DEFAULT_FILTERS, cityQsString, filterGigs, filterVenues, freshness, genreOptions, gigStatus,
  parseCityQs, periodRange,
} from '../../docs/app/city_filters.js';

test('주소 읽기: 알 수 없는 값은 기본값으로, 이름은 길이 제한', () => {
  const st = parseCityQs('sido=서울&gu=마포구&tab=recent&period=week&cgenre=록·밴드&size=S&scene=indie&cand=1&x=1');
  assert.deepEqual(st, { sido: '서울', gu: '마포구', sub: '', tab: 'recent', period: 'week', genre: '록·밴드', size: 'S', scene: 'indie', cand: true, scope: '' });
  const bad = parseCityQs('tab=zzz&period=year&size=Q&scene=x&cand=2&scope=nope');
  assert.equal(bad.tab, 'upcoming');
  assert.equal(bad.period, DEFAULT_FILTERS.period);
  assert.equal(bad.size, '');
  assert.equal(bad.scene, '');
  assert.equal(bad.cand, false);
  assert.equal(bad.scope, '');
  assert.equal(parseCityQs(`gu=${'가'.repeat(80)}`).gu.length, 30);
});

test('주소 쓰기: 기본값은 빼고, 읽으면 같은 상태 (왕복)', () => {
  assert.equal(cityQsString({ ...DEFAULT_FILTERS, sido: '', gu: '', sub: '', tab: 'upcoming', scope: '' }), '');
  const st = { sido: '경남', gu: '창원시', sub: '의창구', tab: 'venues', period: 'month', genre: '', size: 'M', scene: 'mainstream', cand: true, scope: 'all' };
  const qs = cityQsString(st);
  assert.match(qs, /sido=%EA%B2%BD%EB%82%A8/);
  assert.doesNotMatch(qs, /genre=/);
  assert.match(cityQsString({ ...st, genre: '힙합' }), /cgenre=/);   // 앱 전체 'genre'(후보 필터)와 겹치지 않게
  assert.deepEqual(parseCityQs(qs), st);
  for (const k of new URLSearchParams(qs).keys()) assert.ok(CITY_QS_KEYS.includes(k));
});

test('기간: 다가오는 = 오늘부터 앞으로, 최근 = 오늘 전으로 (이번 주 7일 · 이번 달 · 30일)', () => {
  assert.deepEqual(periodRange('week', '2026-11-29', 'upcoming'), ['2026-11-29', '2026-12-05']);
  assert.deepEqual(periodRange('month', '2026-11-29', 'upcoming'), ['2026-11-29', '2026-11-30']);
  assert.deepEqual(periodRange('d30', '2026-11-29', 'upcoming'), ['2026-11-29', '2026-12-29']);
  assert.deepEqual(periodRange('week', '2026-11-29', 'recent'), ['2026-11-22', '2026-11-28']);
  assert.deepEqual(periodRange('month', '2026-11-29', 'recent'), ['2026-11-01', '2026-11-28']);
  assert.deepEqual(periodRange('d30', '2026-11-29', 'recent'), ['2026-10-30', '2026-11-28']);
});

test('공연 상태 꼬리표: 오늘 · 예정 · 지남', () => {
  assert.equal(gigStatus('2026-11-29', '2026-11-29').label, '오늘');
  assert.equal(gigStatus('2026-12-01', '2026-11-29').label, '예정');
  assert.equal(gigStatus('2026-11-20', '2026-11-29').label, '지남');
  assert.equal(gigStatus('2026-11-29', '2026-11-29').key, 'today');
});

const GIGS = [
  { date: '2026-11-29', venue: 'Club FF', teams: [{ key: 'a', name: 'A', genre: '록·밴드' }] },
  { date: '2026-12-02', venue: '롤링홀', teams: [{ key: 'b', name: 'B', genre: '힙합' }, { key: 'c', name: 'C', genre: '' }] },
  { date: '2026-12-20', venue: '큰 홀', teams: [{ key: 'd', name: 'D', genre: '록·밴드' }] },
];
const INFO = new Map([
  ['Club FF', { name: 'Club FF', tier: 'S', scene: 'indie', nights12: 100 }],
  ['롤링홀', { name: '롤링홀', tier: 'M', scene: 'indie', nights12: 80 }],
  ['큰 홀', { name: '큰 홀', tier: 'XL', scene: 'mainstream', nights12: 3 }],
]);
const CAND = new Map([['b', { rank: 4 }]]);

test('공연 거르기: 기간·장르·공연장 크기·인디/대형·우리 후보만', () => {
  const f = { ...DEFAULT_FILTERS };
  const run = over => filterGigs(GIGS, { ...f, ...over }, { asOf: '2026-11-29', dir: 'upcoming', venueInfo: INFO, candRank: CAND }).map(g => g.venue);
  assert.deepEqual(run({}), ['Club FF', '롤링홀', '큰 홀']);
  assert.deepEqual(run({ period: 'week' }), ['Club FF', '롤링홀']);
  assert.deepEqual(run({ genre: '록·밴드' }), ['Club FF', '큰 홀']);
  assert.deepEqual(run({ size: 'S' }), ['Club FF']);
  assert.deepEqual(run({ scene: 'mainstream' }), ['큰 홀']);
  assert.deepEqual(run({ cand: true }), ['롤링홀']);
});

test('공연장 거르기: 크기·인디/대형만 (기간·장르·후보는 공연에만)', () => {
  const list = [...INFO.values()];
  assert.deepEqual(filterVenues(list, { ...DEFAULT_FILTERS, size: 'XL' }).map(v => v.name), ['큰 홀']);
  assert.deepEqual(filterVenues(list, { ...DEFAULT_FILTERS, scene: 'indie', cand: true, genre: '힙합' }).map(v => v.name), ['Club FF', '롤링홀']);
});

test('장르 고르기 목록: 공연에 나온 장르, 많은 순, 빈 장르는 뺌', () => {
  assert.deepEqual(genreOptions(GIGS), ['록·밴드', '힙합']);
});

test('최근 업데이트: 날짜·시각 + 몇 시간 전, 24시간 넘으면 오래됨', () => {
  const now = Date.parse('2026-11-29T17:20:00+09:00');
  const f = freshness('2026-11-29T14:14:52+09:00', now);
  assert.equal(f.text, '최근 업데이트 11.29 14:14 · 3시간 전');
  assert.equal(f.stale, false);
  const old = freshness('2026-11-27T21:00:00+09:00', now);
  assert.equal(old.stale, true);
  assert.match(old.text, /1일 전|2일 전/);
  assert.equal(freshness('', now), null);
  assert.equal(freshness('2026-11-29T17:10:00+09:00', now).text, '최근 업데이트 11.29 17:10 · 방금 전');
});
