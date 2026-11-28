// 페스티벌 회차표 한 줄 — 공식 라인업 수(해외 포함)와 종류 꼬리표 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { editionRowHtml, festivalKindLabel } from '../../docs/app/views/festival_rows.js';

test('라인업 칸: 국내 팀 수 + 공식 전체 수(해외 포함)', () => {
  const html = editionRowHtml('2024', { lineup: 42, official_lineup: 58, later_winners: [] });
  assert.match(html, /42팀/);
  assert.match(html, /공식 58/);
});

test('공식 수가 없으면 국내 팀 수만', () => {
  const html = editionRowHtml('2021', { lineup: 7, later_winners: [] });
  assert.doesNotMatch(html, /공식/);
});

test('종류 꼬리표: 정답 표 · 라인업 표 · 신호', () => {
  assert.equal(festivalKindLabel('outcome'), '수상·선정 프로그램');
  assert.equal(festivalKindLabel('lineup'), '공식 라인업');
  assert.equal(festivalKindLabel('signal'), '신호(라인업)');
});

import { catalogTableHtml } from '../../docs/app/views/festival_rows.js';

test('날짜·장소만 표: 페스티벌마다 한 줄, 회차 연도는 근거 글 링크, 라인업 페스티벌은 페이지로', () => {
  const html = catalogTableHtml([
    { name: '잔다리페스타', festival: null, editions: { 2024: { dates: ['2024-10-03', '2024-10-04'], venue: '홍대 일대', url: 'https://www.festivallife.kr/festival/?bmode=view&idx=2' } } },
    { name: '그랜드민트페스티벌', festival: 'gmf', editions: { 2022: { dates: ['2022-10-22'], venue: '올림픽공원', url: 'https://www.festivallife.kr/festival/?bmode=view&idx=1' } } },
  ]);
  assert.match(html, /잔다리페스타/);
  assert.match(html, /10\/03~10\/04/);
  assert.match(html, /홍대 일대/);
  assert.match(html, /href="https:\/\/www\.festivallife\.kr\/festival\/\?bmode=view&amp;idx=2"/);
  assert.match(html, /href="#\/festival\/gmf"/);
  assert.equal((html.match(/<tr>/g) || []).length, 3);   // 머리 1 + 2줄
});

test('목록이 비면 빈 글자', () => {
  assert.equal(catalogTableHtml([]), '');
});

// ---------- 2026-11-29 페스티벌 화면 완성도: 회차표 날짜·장소·근거, 23곳 회차 표, 날짜·장소만 표, 다가오는 페스티벌 ----------
import { dateOnlyRows, editionMatrixHtml, upcomingHtml, upcomingItems } from '../../docs/app/views/festival_rows.js';

test('회차표 한 줄: 날짜·장소·근거 글 링크', () => {
  const html = editionRowHtml('2025', { lineup: 30, official_lineup: 33, later_winners: [], days: ['2025-10-18', '2025-10-19'],
    venue: '올림픽공원 (서울특별시 송파구)', source_url: 'https://www.festivallife.kr/festival/?bmode=view&idx=9' });
  assert.match(html, /10\/18~10\/19/);
  assert.match(html, /올림픽공원/);
  assert.match(html, /href="https:\/\/www\.festivallife\.kr\/festival\/\?bmode=view&amp;idx=9"/);
});

const FP = {
  festivals: {
    gmf: { label: '그랜드 민트 페스티벌', kind: 'lineup', teams_total: 147, editions: {
      2024: { lineup: 67, official_lineup: 67, later_winners_total: 6, date: '2024-10-26' },
      2026: { lineup: 50, official_lineup: 50, later_winners_total: 0, date: '2026-10-17' } } },
    countdown: { label: '카운트다운 판타지', kind: 'lineup', teams_total: 20, editions: {
      2026: { lineup: 20, upcoming: true, date: '2026-12-31', days: ['2026-12-31'], venue: '킨텍스', source_url: 'https://www.festivallife.kr/festival/?bmode=view&idx=5',
        teams: [{ team_key: 'oysters', name: '오이스터즈' }, { team_key: 'cnblue', name: 'CNBLUE' }, { team_key: 'kachisan', name: '까치산' }] } } },
  },
  catalog: [
    { name: '카운트다운판타지', festival: 'countdown', editions: { 2026: { dates: ['2026-12-31'], venue: '킨텍스', url: 'https://www.festivallife.kr/festival/?bmode=view&idx=5' } } },
    { name: '어떤 겨울 페스티벌', festival: null, editions: { 2026: { dates: ['2027-01-10'], venue: '서울', url: 'https://www.festivallife.kr/festival/?bmode=view&idx=6' } } },
    { name: '먼 봄 페스티벌', festival: null, editions: { 2026: { dates: ['2027-05-01'], venue: '부산', url: 'u' } } },
    { name: '지난 페스티벌', festival: null, editions: { 2025: { dates: ['2025-05-01'], venue: '대구', url: 'u' }, 2023: { dates: ['2023-05-01'], venue: '대구', url: 'u' } } },
  ],
};

test('다가오는 페스티벌: 기준일부터 90일 안 — 라인업 페스티벌은 팀 수, 목록에만 있으면 라인업 없음, 날짜순', () => {
  const items = upcomingItems(FP, '2026-11-29', 90);
  assert.deepEqual(items.map(i => i.name), ['카운트다운 판타지', '어떤 겨울 페스티벌']);   // 5월은 90일 밖, 같은 페스티벌은 한 줄
  assert.equal(items[0].festival, 'countdown');
  assert.equal(items[0].teams.length, 3);
  assert.equal(items[1].teams.length, 0);
});

test('다가오는 페스티벌 표: 라인업 속 우리 후보(후보 순위 순)와 라인업 없음 표시', () => {
  const cand = new Map([['kachisan', { score: 5.1, rank: 12 }], ['oysters', { score: 4.2, rank: 40 }]]);
  const html = upcomingHtml(upcomingItems(FP, '2026-11-29', 90), cand);
  assert.match(html, /12\/31/);
  assert.ok(html.indexOf('까치산') < html.indexOf('오이스터즈'));   // 후보 순위 순
  assert.doesNotMatch(html, /CNBLUE/);                               // 후보 아닌 팀은 이름 대신 수만
  assert.match(html, /후보 2팀/);
  assert.match(html, /라인업 아직 없음/);
  assert.match(html, /href="#\/festival\/countdown"/);
});

test('23곳 회차 표: 페스티벌마다 한 줄, 연도 칸 = 국내 N / 공식 M, 누적 팀 많은 순', () => {
  const html = editionMatrixHtml(FP.festivals);
  assert.match(html, /<th[^>]*>2024<\/th>/);
  assert.match(html, /67 <span[^>]*>\/ 67<\/span>/);
  assert.ok(html.indexOf('그랜드 민트') < html.indexOf('카운트다운'));
  assert.match(html, /예정/);
});

test('날짜·장소만 표의 줄: 라인업 페스티벌과 연결된 곳은 빼고 최근 회차 날짜 순', () => {
  const rows = dateOnlyRows(FP.catalog);
  assert.deepEqual(rows.map(r => r.name), ['먼 봄 페스티벌', '어떤 겨울 페스티벌', '지난 페스티벌']);
});
