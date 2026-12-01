// 팀 비교 그래프 계산 — 주 단위 누적·값 방식·사건 표식·산점도 구역·주소·CSV (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  applyValueMode, buildMetricSeries, buildTeamSeries, compareOptsQs, csvCell, cumulativeAt, dedupeSignals,
  earliestDate, eventMarkers, lineCsv, metricDates, niceTicks, parseCompareOpts, quadrantNames, quadrants,
  scatterCsv, scatterValue, teamStyle, weekGrid, DEFAULT_OPTS,
} from '../../docs/app/compare_series.js';

const AS_OF = '2026-11-28';
const TL = [
  { signal_date: '2026-01-10', branch: '공연', source: 'indistreet', venue: '클럽A' },
  { signal_date: '2026-01-10', branch: '공연', source: 'kopis', venue: '클럽A' },     // 같은 공연, 다른 출처 → 한 번
  { signal_date: '2026-03-01', branch: '공연', source: 'indistreet', venue: '클럽B' },
  { signal_date: '2026-06-01', branch: '공연', source: 'indistreet', venue: '클럽A' },
  { signal_date: '2026-06-02', branch: '큐레이션', source: 'izm' },
  { signal_date: '2026-06-02', branch: '큐레이션', source: 'visla' },
  { signal_date: '2026-07-01', branch: '발매', source: 'bugs' },
  { signal_date: '2026-07-01', branch: '발매', source: 'melon' },                    // 같은 날 발매 → 한 번
  { signal_date: '2027-01-01', branch: '공연', source: 'kopis', venue: '클럽C' },     // 기준일 뒤 → 뺌
  { signal_date: 'bad', branch: '공연' },
];

test('겹친 신호 빼기: 같은 날 같은 공연장·같은 날 발매는 한 번, 기준일 뒤·날짜 이상은 뺌', () => {
  const s = dedupeSignals(TL, AS_OF);
  assert.equal(s.length, 6);
  assert.equal(s[0].date, '2026-01-10');
  assert.equal(TL.length, 10, '원래 배열 그대로');
});

test('지표별 날짜: 공연장 수는 처음 간 공연장만', () => {
  const s = dedupeSignals(TL, AS_OF);
  assert.deepEqual(metricDates(s, 'gigs'), ['2026-01-10', '2026-03-01', '2026-06-01']);
  assert.deepEqual(metricDates(s, 'venues'), ['2026-01-10', '2026-03-01']);
  assert.deepEqual(metricDates(s, 'media'), ['2026-06-02', '2026-06-02']);
  assert.equal(metricDates(s, 'signals').length, 6);
});

test('주 끝 날짜: 마지막 = 기준일, 7일 간격, 1년이면 53칸 안팎', () => {
  const w = weekGrid(AS_OF, '1y');
  assert.equal(w.at(-1), AS_OF);
  assert.equal(w.at(-2), '2026-11-21');
  assert.ok(w[0] <= '2025-11-28' && w.length >= 53 && w.length <= 54);
  assert.deepEqual(weekGrid('nope', '1y'), []);
});

test("'전체'는 가장 이른 신호부터, 길면 점 간격을 늘려 260칸 안쪽", () => {
  const w = weekGrid(AS_OF, 'all', '2016-01-01');
  assert.ok(w.length <= 261, `점 ${w.length}개`);
  assert.ok(w[0] <= '2016-01-01');
  assert.equal(w.at(-1), AS_OF);
  assert.ok(weekGrid(AS_OF, 'all', '').length >= 53, '신호가 없으면 1년');
});

test('주 끝마다 쌓인 수', () => {
  assert.deepEqual(cumulativeAt(['2026-01-02', '2026-01-09', '2026-01-09'], ['2026-01-01', '2026-01-08', '2026-01-15']), [0, 1, 3]);
});

test('값 방식: 그대로 · 늘어난 수 · 늘어난 비율(첫날 0이면 null)', () => {
  assert.deepEqual(applyValueMode([4, 5, 8], 'raw'), [4, 5, 8]);
  assert.deepEqual(applyValueMode([4, 5, 8], 'delta'), [0, 1, 4]);
  assert.deepEqual(applyValueMode([4, 5, 8], 'pct'), [0, 25, 100]);
  assert.deepEqual(applyValueMode([0, 2], 'pct'), [null, null]);
  assert.deepEqual(applyValueMode([], 'delta'), []);
});

test('팀 색: 7색을 팀 순서대로, 8번째 팀부터 같은 색 + 점선', () => {
  assert.deepEqual(teamStyle(0), { slot: 1, dashed: false });
  assert.deepEqual(teamStyle(6), { slot: 7, dashed: false });
  assert.deepEqual(teamStyle(7), { slot: 1, dashed: true });
  assert.deepEqual(teamStyle(9), { slot: 3, dashed: true });
});

test('팀별 꺾은선: 값 방식이 적용되고 raw 도 남음', () => {
  const signals = dedupeSignals(TL, AS_OF);
  const weeks = ['2026-02-01', '2026-06-30', AS_OF];
  const [s] = buildTeamSeries([{ key: 'a', name: '가', signals }], { metric: 'gigs', mode: 'delta', weeks });
  assert.deepEqual(s.raw, [1, 3, 3]);
  assert.deepEqual(s.values, [0, 2, 2]);
  assert.equal(s.slot, 1);
  const ms = buildMetricSeries({ signals }, { metrics: ['gigs', 'venues', 'nope'], mode: 'raw', weeks });
  assert.deepEqual(ms.map(x => x.key), ['gigs', 'venues']);
  assert.deepEqual(ms[1].values, [1, 2, 2]);
  assert.equal(earliestDate([signals, []]), '2026-01-10');
});

test('사건 표식: 고른 종류만, 같은 주는 묶고 번호는 1부터, 기간 밖은 뺌', () => {
  const weeks = ['2026-01-07', '2026-01-14', '2026-01-21'];
  const teams = [
    { key: 'a', name: '가', firstRelease: '2026-01-09', events: [
      { date: '2026-01-12', kind: 'big_venue_first', kind_label: '큰 공연장 첫 출연' },
      { date: '2026-01-20', kind: 'first_mention', kind_label: '첫 언급' },
      { date: '2025-12-01', kind: 'magazine', kind_label: '매체 첫 소개' },
    ] },
    { key: 'b', name: '나', events: [{ date: '2026-01-19', kind: 'selection', kind_label: '선정·지원' }] },
  ];
  const m = eventMarkers(teams, ['release', 'stage', 'selection', 'media'], weeks);
  assert.equal(m.length, 2);
  assert.deepEqual(m.map(x => [x.n, x.index, x.items.length]), [[1, 1, 2], [2, 2, 1]]);
  assert.equal(m[0].items[0].type, 'release');
  assert.equal(eventMarkers(teams, [], weeks).length, 0);
  assert.equal(eventMarkers(teams, ['mention'], weeks)[0].items[0].label, '첫 언급');
});

test('산점도 값: 최근 1년 공연·2년 공연장·점수·팬 수(없으면 null)', () => {
  const signals = dedupeSignals(TL, AS_OF);
  const t = { signals, score: '12.5', fans: '' };
  assert.equal(scatterValue(t, 'gigs1y', AS_OF), 3);
  assert.equal(scatterValue(t, 'venues2y', AS_OF), 2);
  assert.equal(scatterValue(t, 'media', AS_OF), 2);
  assert.equal(scatterValue(t, 'signals90', AS_OF), 0);
  assert.equal(scatterValue(t, 'score', AS_OF), 12.5);
  assert.equal(scatterValue(t, 'fans', AS_OF), null);
  assert.equal(scatterValue(t, 'nope', AS_OF), null);
});

test('네 구역 이름은 해요체, 세로 지표 먼저', () => {
  const n = quadrantNames('media', 'gigs1y');
  assert.equal(n.hh, '공연 많고 소개도 많아요');
  assert.equal(n.hl, '공연 많고 소개는 적어요');
  assert.equal(n.lh, '공연 적고 소개는 많아요');
  assert.equal(n.ll, '공연 적고 소개도 적어요');
  assert.equal(quadrantNames('score', 'venues2y').hh, '공연장 많고 점수도 높아요');
});

test('구역 나누기: 고른 팀들 가운데값 기준, 값 없는 팀은 따로', () => {
  const q = quadrants([
    { key: 'a', name: '가', x: 1, y: 10 }, { key: 'b', name: '나', x: 9, y: 2 },
    { key: 'c', name: '다', x: 5, y: 5 }, { key: 'd', name: '라', x: null, y: 3 },
  ], 'media', 'gigs1y');
  assert.equal(q.xMid, 5);
  assert.equal(q.yMid, 5);
  assert.deepEqual(q.points.map(p => p.q), ['hl', 'lh', 'll']);
  assert.equal(q.missing.length, 1);
});

test('주소 옵션: 모르는 값은 기본값, 기본값은 주소에 안 적음, 왕복해도 같음', () => {
  assert.deepEqual(parseCompareOpts(''), { ...DEFAULT_OPTS, events: [...DEFAULT_OPTS.events], im: [...DEFAULT_OPTS.im] });
  assert.equal(compareOptsQs(parseCompareOpts('')), '');
  const o = parseCompareOpts('m=venues&p=all&v=pct&ev=stage,mention,zzz&aft=1&sx=score&sy=fans&tab=insight&one=포져군단&im=media,gigs');
  assert.equal(o.metric, 'venues');
  assert.deepEqual(o.events, ['stage', 'mention']);
  assert.deepEqual(o.im, ['media', 'gigs']);
  assert.deepEqual(parseCompareOpts(compareOptsQs(o)), o);
  assert.equal(parseCompareOpts('m=x&p=9y&v=q').metric, 'gigs');
  assert.deepEqual(parseCompareOpts('ev=none').events, []);
  assert.equal(compareOptsQs({ ...parseCompareOpts(''), events: [] }), 'ev=none');
});

test('CSV: 그래프 값 그대로, 식 주입 막기', () => {
  assert.equal(csvCell('=SUM(A1)'), "'=SUM(A1)");
  assert.equal(csvCell('-3'), '-3');
  assert.equal(csvCell('a,b'), '"a,b"');
  assert.equal(csvCell(null), '');
  const csv = lineCsv(['2026-01-01', '2026-01-08'], [{ name: '가', values: [1, 2] }, { name: '나,다', values: [0, null] }]);
  assert.equal(csv, '날짜,가,"나,다"\n2026-01-01,1,0\n2026-01-08,2,\n');
  const q = quadrants([{ key: 'a', name: '가', x: 1, y: 2 }, { key: 'b', name: '나', x: null, y: 1 }], 'media', 'gigs1y');
  assert.match(scatterCsv(q, '소개', '공연'), /^팀,공연,소개,구역\n가,2,1,/);
});

test('축 눈금: 0을 포함하고 깔끔한 간격', () => {
  assert.deepEqual(niceTicks(0, 37), { min: 0, max: 40, ticks: [0, 10, 20, 30, 40] });
  assert.deepEqual(niceTicks(-12, 30).ticks[0], -20);
  assert.deepEqual(niceTicks(0, 0).ticks, [0, 0.2, 0.4, 0.6, 0.8, 1]);
});
