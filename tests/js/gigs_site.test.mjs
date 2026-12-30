// 새 공연 찾기 앱(site/, Evidence) 공용 도우미 — 날짜 범위 · 거리 · 내 취향 저장 · SQL 글자 처리 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  dateRange, formatDay, haversineKm, sortByDistance, groupTeams,
  sqlString, sqlList, readFavs, writeFavs, toggleFav, FAV_KEY, readQuery,
} from '../../site/components/gigs.js';

const fakeStorage = (init = {}) => {
  const m = new Map(Object.entries(init));
  return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), _m: m };
};

test('dateRange: 오늘 · 이번 주(7일) · 주말(다가오는 토·일)', () => {
  const wed = new Date(2026, 11, 30); // 2026-12-30 수
  assert.deepEqual(dateRange(wed, 'today'), { from: '2026-12-30', to: '2026-12-30' });
  assert.deepEqual(dateRange(wed, 'week'), { from: '2026-12-30', to: '2027-01-05' });
  assert.deepEqual(dateRange(wed, 'weekend'), { from: '2027-01-02', to: '2027-01-03' });
  const sun = new Date(2027, 0, 3);
  assert.deepEqual(dateRange(sun, 'weekend'), { from: '2027-01-03', to: '2027-01-03' });
  const sat = new Date(2027, 0, 2);
  assert.deepEqual(dateRange(sat, 'weekend'), { from: '2027-01-02', to: '2027-01-03' });
});

test('dateRange: 모르는 값은 이번 주로', () => {
  assert.deepEqual(dateRange(new Date(2026, 11, 30), 'x'), { from: '2026-12-30', to: '2027-01-05' });
});

test('formatDay: 문자열·Date 모두 "12월 31일 (목)"', () => {
  assert.equal(formatDay('2026-12-31'), '12월 31일 (목)');
  assert.equal(formatDay(new Date(2027, 0, 2)), '1월 2일 (토)');
  assert.equal(formatDay(null), '');
});

test('haversineKm: 홍대 → 서울시청 약 4~6km', () => {
  const d = haversineKm({ lat: 37.5548, lon: 126.9294 }, { lat: 37.5663, lon: 126.9779 });
  assert.ok(d > 4 && d < 6, String(d));
  assert.equal(haversineKm({ lat: 1, lon: 1 }, { lat: 1, lon: 1 }), 0);
});

test('sortByDistance: 좌표 없는 줄은 빼고 가까운 순, 원본은 그대로', () => {
  const rows = [
    { id: 'far', lat: 35.1, lon: 129.0 },
    { id: 'none', lat: null, lon: null },
    { id: 'near', lat: 37.55, lon: 126.93 },
  ];
  const out = sortByDistance(rows, { lat: 37.5548, lon: 126.9294 });
  assert.deepEqual(out.map(r => r.id), ['near', 'far']);
  assert.ok(out[0].km < 1);
  assert.equal(rows[0].km, undefined);
  assert.deepEqual(sortByDistance(rows, null), []);
});

test('groupTeams: 공연별 출연 팀 묶기(순서 유지, 중복 제거)', () => {
  const g = groupTeams([
    { event_id: 'a', team_key: 'x', team_name: 'X' },
    { event_id: 'a', team_key: 'y', team_name: 'Y' },
    { event_id: 'a', team_key: 'x', team_name: 'X' },
    { event_id: 'b', team_key: 'z', team_name: 'Z' },
  ]);
  assert.deepEqual(g.get('a').map(t => t.team_key), ['x', 'y']);
  assert.equal(g.get('b').length, 1);
  assert.equal(groupTeams(null).size, 0);
});

test('sqlString · sqlList: 따옴표 막기', () => {
  assert.equal(sqlString("o'neil"), "'o''neil'");
  assert.equal(sqlString(null), "''");
  assert.equal(sqlList(['a', "b'c"]), "('a','b''c')");
  assert.equal(sqlList([]), '(NULL)');
});

test('내 취향: localStorage 읽기·쓰기·토글(새 배열)', () => {
  const s = fakeStorage();
  assert.deepEqual(readFavs(s), []);
  const one = toggleFav([], 'a');
  assert.deepEqual(one, ['a']);
  const base = ['a', 'b'];
  const removed = toggleFav(base, 'a');
  assert.deepEqual(removed, ['b']);
  assert.deepEqual(base, ['a', 'b']);
  writeFavs(s, ['a', 'b']);
  assert.equal(s._m.get(FAV_KEY), '["a","b"]');
  assert.deepEqual(readFavs(s), ['a', 'b']);
});

test('내 취향: 깨진 값·없는 저장소는 빈 목록', () => {
  assert.deepEqual(readFavs(fakeStorage({ [FAV_KEY]: '{oops' })), []);
  assert.deepEqual(readFavs(fakeStorage({ [FAV_KEY]: '{"a":1}' })), []);
  assert.deepEqual(readFavs(null), []);
  assert.doesNotThrow(() => writeFavs(null, ['a']));
});

test('readQuery: 주소 조건값 읽기(없으면 빈 글자)', () => {
  assert.equal(readQuery('?team=%EC%83%88%EC%86%8C%EB%85%84', 'team'), '새소년');
  assert.equal(readQuery('', 'team'), '');
  assert.equal(readQuery('?v=a&team=b', 'team'), 'b');
});
