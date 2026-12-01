// 공연 일정 화면 #/gigs 표 줄 (docs/app/views/gigs_rows.js) — 이름 = 링크, 후보는 #순위, 상태 꼬리표 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { gigRowHtml, gigsTableHtml, gigDateText, TEAMS_SHOWN } from '../../docs/app/views/gigs_rows.js';

const ASOF = '2026-12-01';
const ctx = {
  asOf: ASOF,
  placeOf: v => (v === '클럽 빵' ? { sido: '서울', gu: '마포구' } : { sido: '', gu: '' }),
  candRank: new Map([['b', { rank: 12 }]]),
  venueName: v => (v === '클럽 빵' ? '클럽빵' : v),
};
const gig = { kind: 'gig', date: ASOF, end: ASOF, venue: '클럽 빵', name: '클럽 빵', festival: null, url: '', teams: [{ key: 'a', name: '에이' }, { key: 'b', name: '비<' }] };

test('공연 줄: 날짜·오늘 꼬리표 · 공연장 이름 링크 · 팀 이름 링크(후보 #순위 먼저) · 지역', () => {
  const html = gigRowHtml(gig, ctx);
  assert.match(html, /12\.01 \(화\)/);
  assert.match(html, /pp-status is-today">오늘</);
  assert.match(html, /href="#\/venue\/%ED%81%B4%EB%9F%BD%20%EB%B9%B5"><strong>클럽빵</);
  assert.match(html, /href="#\/team\/b"[^>]*>비&lt;<\/a><span class="pp-rank"[^>]*>#12</);
  assert.ok(html.indexOf('#/team/b') < html.indexOf('#/team/a'), '후보가 먼저');
  assert.match(html, /서울 마포구/);
  assert.doesNotMatch(html, /<button/, '이름 옆 단추 없음');
});

test('페스티벌 줄: 페스티벌 이름은 페스티벌 페이지로, 장소는 옅은 글자, 여러 날은 기간', () => {
  const fest = { kind: 'fest', date: '2026-12-10', end: '2026-12-11', venue: '올림픽공원', name: '겨울 페스타', festival: 'winter', url: '', teams: [] };
  const html = gigRowHtml(fest, ctx);
  assert.match(html, /href="#\/festival\/winter"/);
  assert.match(html, /페스티벌/);
  assert.match(html, /올림픽공원/);
  assert.match(html, /12\.10 \(목\) ~ 12\.11/);
  assert.match(html, /pp-status is-soon">예정</);
  assert.match(html, /라인업 자료 없음/);
});

test('팀이 많으면 앞의 몇 팀만, 나머지는 외 N팀', () => {
  const teams = Array.from({ length: TEAMS_SHOWN + 3 }, (_, i) => ({ key: `t${i}`, name: `팀${i}` }));
  const html = gigRowHtml({ ...gig, teams }, ctx);
  assert.equal((html.match(/#\/team\//g) || []).length, TEAMS_SHOWN);
  assert.match(html, /외 3팀/);
});

test('표: 머리줄 날짜·공연장·출연 팀·지역, 빈 목록은 빈 글자', () => {
  const html = gigsTableHtml([gig], ctx);
  for (const h of ['날짜', '공연장·페스티벌', '출연 팀', '지역']) assert.match(html, new RegExp(`<th[^>]*>${h}`));
  assert.equal(gigsTableHtml([], ctx), '');
  assert.equal(gigDateText({ date: '2026-12-01', end: '2026-12-01' }), '12.01 (화)');
});

test('이름·팀 칸은 한 덩어리로 감싼다 (375 쌓인 표에서 링크마다 쪼개지지 않게)', () => {
  const html = gigRowHtml(gig, ctx);
  assert.match(html, /data-label="출연 팀"><span class="gg-cell">/);
  assert.match(html, /data-label="공연장·페스티벌"><span class="gg-cell">/);
});
