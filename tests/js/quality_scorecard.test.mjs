// 주간 품질 점수판 표(docs/app/quality_scorecard.js) · 검수 화면 표본 묶음(docs/app/review_data.js) (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { scorecardBlockHtml, scorecardCellHtml, baselineLineHtml } from '../../docs/app/quality_scorecard.js';
import { parseReviewCsv, withSampleRows, isSampleRow } from '../../docs/app/review_data.js';

const CARD = {
  week: '2026-W48', prev_week: '2026-W47', as_of: '2026-11-28',
  scopes: [{ id: 'top50', label: '상위 50', teams: 50 }, { id: 'top300', label: '상위 300', teams: 300 }, { id: 'outcome', label: '정답 팀', teams: 246 }],
  groups: [{ id: 'fill', label: '채움률', note: '높을수록 좋음' }, { id: 'fresh', label: '최신성', note: '낮을수록 좋음' }, { id: 'acc', label: '정확도', note: '' }],
  rows: [
    { group: 'fill', id: 'fill.debut', label: '데뷔일', better: 'high', values: {
      top50: { pct: 82, n: 41, d: 50, sub: '', prev: 80, delta: 2 },
      top300: { pct: 44, n: 132, d: 300, sub: '', prev: 45.5, delta: -1.5 },
      outcome: { pct: 77.2, n: 190, d: 246, sub: '' } } },
    { group: 'fresh', id: 'fresh.link', label: '링크', better: 'low', values: {
      top50: { pct: 0, n: 0, d: 74, sub: '중앙값 1일 · 날짜 없음 20.4%', prev: 0, delta: 0 } } },
    { group: 'acc', id: 'acc.debut', label: '데뷔일', better: 'high', values: { all: { pct: null, n: 0, d: 0, sub: '검수 전 · 표본 30 · 2026-11' } } },
  ],
};

test('칸: 값은 위, 변동·분자/분모는 아래 줄 (순위 변동은 숫자 뒤에 붙이지 않는다)', () => {
  const html = scorecardCellHtml(CARD.rows[0].values.top50, 'high');
  assert.match(html, /^<td class="num"/);
  assert.match(html, /82%/);
  assert.match(html, /<div class="small muted">▲2 · 41\/50<\/div>/);
  assert.match(scorecardCellHtml(CARD.rows[0].values.top300, 'high'), /▼1\.5 · 132\/300/);
  assert.match(scorecardCellHtml(CARD.rows[0].values.outcome, 'high'), /<div class="small muted">190\/246<\/div>/);   // 지난주 값이 없으면 화살표 없음
});

test('칸: 좋아진 변동인지 말풍선으로 알려 준다 (최신성은 낮을수록 좋음)', () => {
  assert.match(scorecardCellHtml({ pct: 10, n: 1, d: 10, sub: '', prev: 20, delta: -10 }, 'low'), /title="[^"]*좋아짐/);
  assert.match(scorecardCellHtml({ pct: 10, n: 1, d: 10, sub: '', prev: 20, delta: -10 }, 'high'), /title="[^"]*나빠짐/);
});

test('칸: 값이 없으면 —, 설명이 있으면 아래 줄에', () => {
  assert.match(scorecardCellHtml(undefined, 'high'), /^<td class="num muted">—<\/td>$/);
  const html = scorecardCellHtml(CARD.rows[2].values.all, 'high');
  assert.match(html, /—/);
  assert.match(html, /검수 전 · 표본 30/);
});

test('표 한 장: 묶음 머리줄 + 숫자 칸 머리글도 오른쪽 정렬', () => {
  const html = scorecardBlockHtml(CARD);
  assert.match(html, /<h2>메타데이터 품질 점수판<\/h2>/);
  assert.match(html, /2026-W48/);
  assert.match(html, /지난 기록 2026-W47/);
  assert.equal((html.match(/<th class="num[^"]*"/g) || []).length, 4);          // 상위 50·300·정답 팀·전체
  assert.equal((html.match(/class="qs-group"/g) || []).length, 3);
  assert.match(html, /상위 50<div class="small muted">50팀<\/div>/);
  assert.match(html, /class="table-wrap"/);                                       // 375 폭에서는 표 안에서 가로 스크롤
  assert.match(html, /중앙값 1일/);
  assert.match(html, /href="#\/review"/);
});

test('고정 비교 시점 한 줄 요약(11-28 아침 대비)이 있으면 표 위에 보인다', () => {
  const html = scorecardBlockHtml({ ...CARD, baseline: { text: '11-28 아침 대비 (상위 300): 데뷔일 27.3 → 48.0% (▲20.7) · <b>' } });
  assert.match(html, /class="qs-baseline"><strong>11-28 아침 대비 \(상위 300\): 데뷔일 27\.3 → 48\.0% \(▲20\.7\)/);
  assert.ok(!html.includes('<b>'));
  assert.ok(html.indexOf('qs-baseline') < html.indexOf('<table'));
  assert.ok(!scorecardBlockHtml(CARD).includes('qs-baseline'));
});

test('점수판 파일이 없으면 블록을 그리지 않는다', () => {
  assert.equal(scorecardBlockHtml(null), '');
  assert.equal(scorecardBlockHtml({ rows: [] }), '');
});

test('값에 든 글자는 그대로 태그가 되지 않는다', () => {
  const card = { ...CARD, rows: [{ group: 'fill', id: 'x', label: '<b>x</b>', better: 'high', values: { top50: { pct: 1, n: 1, d: 100, sub: '<i>' } } }] };
  const html = scorecardBlockHtml(card);
  assert.ok(!html.includes('<b>x</b>'));
  assert.ok(!html.includes('<i>'));
});

const QUEUE = parseReviewCsv(`priority,reason,reason_label,team_key,display_name,rank,is_outcome,detail,evidence_url
4,genre,장르 추정·빈칸,pcr,PCR,3,0,대표 장르 빈칸,
`);
const SAMPLE = parseReviewCsv(`priority,reason,reason_label,team_key,display_name,rank,is_outcome,detail,evidence_url,month,item
5,sample_debut@2026-11,표본 · 데뷔일,pcr,PCR,3,0,데뷔(첫 발매) 2024-11-24 — 맞나요?,,2026-11,debut
5,genre,가짜,pcr,PCR,3,0,표본 파일에 섞인 다른 줄,,2026-11,genre
`);

test('검수 화면 줄 = 검수 목록 + 표본 줄(표본 이유만), 표본은 뒤에', () => {
  const rows = withSampleRows(QUEUE, SAMPLE);
  assert.deepEqual(rows.map(r => r.reason), ['genre', 'sample_debut@2026-11']);
  assert.equal(isSampleRow(rows[1]), true);
  assert.equal(isSampleRow(rows[0]), false);
  assert.deepEqual(withSampleRows(QUEUE, []).length, 1);
});

test("홈 '이번 주 숫자' 안 한 줄: 데이터 품질의 고정 시점 대비 요약 + 자세히 링크, 없으면 빈 글자", () => {
  const html = baselineLineHtml({ baseline: { text: '11-28 아침 대비 (상위 300): 데뷔일 27.3 → 47.3% (▲20.0) · <b>' } });
  assert.match(html, /^<p class="home-sub-line small muted" id="homeQualityLine">/);
  assert.match(html, /데이터 품질 — 11-28 아침 대비 \(상위 300\): 데뷔일 27\.3 → 47\.3%/);
  assert.match(html, /href="#\/verify\/quality"/);
  assert.ok(!html.includes('<b>'));
  assert.equal(baselineLineHtml(null), '');
  assert.equal(baselineLineHtml({ rows: [] }), '');
});
