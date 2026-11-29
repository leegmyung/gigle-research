// 사람 검수(docs/app/review_data.js) · 홈 현황 브리핑(docs/app/home_brief.js) (node --test)
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import {
  parseReviewCsv, reviewBadgeHtml, groupByReason, verdictKey, readVerdicts, saveVerdict, verdictsCsv,
  resetReviewMemory, setReviewRows,
} from '../../docs/app/review_data.js';
import { briefItems, briefHtml } from '../../docs/app/home_brief.js';

const CSV = `priority,reason,reason_label,team_key,display_name,rank,is_outcome,detail,evidence_url
1,namesake,동명 위험,시온,시온,,1,"대형 기획사 프로필, 인디 공연 (시온 melon:1)",https://www.melon.com/artist/detail.htm?artistId=1
3,newcomer_unverified,신인 미확인,pcr,PCR,3,0,멜론·스포티파이 프로필 없음,
4,genre,장르 추정·빈칸,pcr,PCR,3,0,대표 장르 빈칸,
`;

function memStorage() {
  const m = new Map();
  return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)) };
}

beforeEach(() => resetReviewMemory());

test('검수 목록 CSV 읽기: 따옴표 안 쉼표, 빈 칸', () => {
  const rows = parseReviewCsv(CSV);
  assert.equal(rows.length, 3);
  assert.equal(rows[0].detail, '대형 기획사 프로필, 인디 공연 (시온 melon:1)');
  assert.equal(rows[1].rank, '3');
  assert.equal(rows[0].rank, '');
  assert.deepEqual(parseReviewCsv(''), []);
});

test('검수 필요 배지: 팀 이유를 우선순위대로 묶어 한 개, 이유가 없으면 빈 글자', () => {
  setReviewRows(parseReviewCsv(CSV));
  const html = reviewBadgeHtml('pcr');
  assert.match(html, /검수 필요/);
  assert.match(html, /신인 미확인/);
  assert.match(html, /href="#\/review\?team=pcr"/);
  assert.match(html, /title="[^"]*장르 추정·빈칸/);
  assert.equal(reviewBadgeHtml('없는팀'), '');
});

test('이유별 묶음: 우선순위 순, 이유마다 줄 수', () => {
  const g = groupByReason(parseReviewCsv(CSV));
  assert.deepEqual(g.map(x => [x.reason, x.rows.length]), [['namesake', 1], ['newcomer_unverified', 1], ['genre', 1]]);
  assert.equal(g[0].label, '동명 위험');
});

test('검수 결과: 맞음/틀림/모름+메모를 브라우저에 저장, 다시 읽힘, CSV 로 내보냄', () => {
  const s = memStorage();
  const rows = parseReviewCsv(CSV);
  assert.equal(verdictKey(rows[0]), '시온|namesake');
  saveVerdict(rows[0], { verdict: 'wrong', memo: '동명이인, 다른 팀' }, s);
  saveVerdict(rows[1], { verdict: 'right', memo: '' }, s);
  const v = readVerdicts(s);
  assert.equal(v['시온|namesake'].verdict, 'wrong');
  const csv = verdictsCsv(rows, v);
  const lines = csv.trim().split('\n');
  assert.equal(lines[0], 'team_key,display_name,reason,reason_label,verdict,verdict_label,memo,detail,checked_at,key_hash,sub_keys');   // 2026-11-29: 핵심 값 지문 칸 추가(뒤에 덧붙임)
  assert.equal(lines.length, 3);   // 결과 적은 2줄만
  assert.match(csv, /시온,시온,namesake,동명 위험,wrong,틀림,"동명이인, 다른 팀"/);
  assert.equal(readVerdicts({ getItem: () => { throw new Error('막힘'); } })['시온|namesake']?.verdict, 'wrong');   // 막혀도 메모리
});

// ---------- 홈 현황 브리핑 ----------
const ALERTS = {
  alerts: [
    { type: 'new_outcome', team_key: 'a', name: '에이', text: '헬로루키 (A등급)', date: '2026-11-27' },
    { type: 'past_outcome', team_key: 'old', name: '옛팀', text: 'CJ 튠업', date: '2021-05-01' },
    { type: 'new_selection', team_key: 'b', name: '비', text: '밴드 디스커버리 선정', date: '2026-11-26' },
    { type: 'rank_jump', team_key: 'c', name: '씨', text: '#200 → #7', date: '2026-11-28', importance: 60, evidence: [{ venue: '클럽FF', date: '2026-11-27' }] },
    { type: 'spike', team_key: 'd', name: '디', text: '1주 언급 9건 (평소 1건)', date: '2026-11-28', importance: 50 },
    { type: 'big_venue_first', team_key: 'e', name: '이', text: '큰 공연장 첫 출연 — 롤링홀', date: '2026-12-02' },
  ],
};
const HEALTH = { ok: false, issues: [{ level: 'error', text: '수집 파일 오류 1건 (인스타)' }] };
const REVIEW = { teams: 271, rows: 497, byReason: [['동명 위험', 3], ['기성 의심', 35]] };

test('현황 브리핑 줄: 새 수상·선정(옛 기록 제외) · 오른 팀과 이유 · 첫 큰 무대 · 데이터 이상 · 검수 필요', () => {
  const items = briefItems({ alerts: ALERTS, health: HEALTH, review: REVIEW });
  const kinds = items.map(i => i.kind);
  assert.deepEqual(kinds, ['outcome', 'rise', 'stage', 'data', 'review']);
  const outcome = items[0];
  assert.match(outcome.text, /새 수상·선정 2건/);
  assert.doesNotMatch(outcome.text, /옛팀/);
  assert.match(items[1].text, /씨/);
  assert.match(items[1].text, /#200 → #7/);
  assert.equal(items[1].go.href, '#/team/c');
  assert.match(items[3].text, /수집 파일 오류/);
  assert.match(items[4].text, /271팀/);
  assert.equal(items[4].go.href, '#/review');
  for (const it of items) {
    assert.ok(it.evidence?.href && it.go?.href, it.kind);   // 각 줄 = 근거 링크 + 바로 가기
  }
});

test('현황 브리핑: 이상 없으면 데이터 줄은 빠짐(위 머리줄·맨 아래 근거 줄에 이미 수집 정상), 알림이 없으면 그 줄도 빠짐 (2026-11-29 홈 정리)', () => {
  const items = briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [], summaryLabel: '수집 정상' }, review: null });
  assert.deepEqual(items.map(i => i.kind), []);
  const html = briefHtml(items, { asOf: '2026-11-28' });
  assert.match(html, /<h1[^>]*>지금 확인할 것<\/h1>/);
  assert.match(html, /2026-11-28/);
  assert.match(html, /지금 확인할 일이 없어요/, '줄이 하나도 없으면 빈 목록 대신 한 줄');
});

test("현황 브리핑 '반영 대기' 줄: 웹에서 올린 검수 결과(review_inbox.json open)가 있으면 'N건 반영 대기', 0이면 줄 없음", () => {
  const healthy = { ok: true, issues: [], summaryLabel: '수집 정상' };
  const on = briefItems({ health: healthy, review: REVIEW, inbox: { open: 3, ok: true } });
  const row = on.find(i => i.kind === 'inbox');
  assert.ok(row, '반영 대기 줄 있음');
  assert.match(row.text, /올린 검수 결과 3건 반영 대기/);
  assert.equal(row.go.href, '#/review');
  assert.ok(on.findIndex(i => i.kind === 'inbox') === on.findIndex(i => i.kind === 'review') + 1, '검수 줄 바로 아래');
  assert.equal(briefItems({ health: healthy, inbox: { open: 0, ok: true } }).some(i => i.kind === 'inbox'), false);
  assert.equal(briefItems({ health: healthy, inbox: null }).some(i => i.kind === 'inbox'), false);
  assert.equal(briefItems({ health: healthy, inbox: { open: 'x' } }).some(i => i.kind === 'inbox'), false, '숫자가 아니면 줄 없음');
});

test("현황 브리핑 머리: '최근 업데이트 … · N분 전' 줄을 받으면 기준일 옆에 (발굴·공연장 탭과 같은 줄)", () => {
  const html = briefHtml([], { asOf: '2026-11-29', updated: '최근 업데이트 2026-11-29 14:14 · 1시간 전' });
  assert.match(html, /최근 업데이트 2026-11-29 14:14 · 1시간 전 · 기준 2026-11-29/);
});

test('현황 브리핑 \'처음 큰 무대\' 줄: 큰 공연장 첫 출연과 큰 페스티벌 첫 출연을 함께 (옛 기록 추가는 뺌)', () => {
  const alerts = { alerts: [
    { type: 'big_venue_first', team_key: 'e', name: '이', text: '큰 공연장 첫 출연 — 롤링홀', date: '2026-12-02' },
    { type: 'festival_first', team_key: 'f', name: '에프', text: '큰 페스티벌 첫 출연 — 펜타포트 2026', date: '2026-11-27' },
    { type: 'past_festival_first', team_key: 'o', name: '옛팀', text: '큰 페스티벌 첫 출연 — 펜타포트 2023', date: '2023-08-04' },
  ] };
  const stage = briefItems({ alerts, health: { ok: true, issues: [] }, review: null }).find(i => i.kind === 'stage');
  assert.match(stage.text, /처음 큰 무대 2팀/);
  assert.match(stage.text, /에프/);
  assert.doesNotMatch(stage.text, /옛팀/);
});

test('현황 브리핑 새 수상·선정 줄: 늦게 확인된 옛 기록은 \'이번 주\' 수에서 빼고 따로 한마디', () => {
  const alerts = { alerts: [
    { type: 'new_selection', team_key: 'a', name: '에이', text: '밴드 디스커버리 선정', date: '2026-11-26' },
    { type: 'new_selection', team_key: 'o', name: '옛팀', text: '부산록페 루키즈 선정 (늦게 확인)', date: '2026-08-13', late: true },
  ] };
  const out = briefItems({ alerts, health: { ok: true, issues: [] } }).find(i => i.kind === 'outcome');
  assert.match(out.text, /이번 주 새 수상·선정 1건/);
  assert.match(out.text, /늦게 확인 1건/);
  assert.doesNotMatch(out.text, /옛팀/);
  const onlyLate = briefItems({ alerts: { alerts: [alerts.alerts[1]] }, health: { ok: true, issues: [] } });
  assert.equal(onlyLate.some(i => i.kind === 'outcome'), false);   // 늦게 확인만 있으면 줄을 만들지 않음(알림 화면에서 봄)
});

test('검수 묶음 줄 수: 기본 10줄 + 나머지 수, 펼치면 전부 (화면 47,999px → 짧게, 2026-11-29)', async () => {
  const { visibleGroupRows } = await import('../../docs/app/review_data.js');
  const rows = Array.from({ length: 25 }, (_, i) => ({ team_key: `t${i}` }));
  assert.deepEqual([visibleGroupRows(rows).shown.length, visibleGroupRows(rows).hidden], [10, 15]);
  assert.deepEqual([visibleGroupRows(rows, { expanded: true }).shown.length, visibleGroupRows(rows, { expanded: true }).hidden], [25, 0]);
  assert.deepEqual([visibleGroupRows(rows.slice(0, 4)).shown.length, visibleGroupRows(rows.slice(0, 4)).hidden], [4, 0]);
});

// 곧 발표(docs/data/outcome_calendar.json) · 예측 명단(docs/predictions/index.json) 줄 (2026-11-29)
const CAL = { as_of: '2026-11-29', lines: ['곧 발표: 음악취향Y 올해의 신인 (예상 12~1월)', '곧 발표: IZM 올해의 신인 (예상 12월)', '곧 발표: 한대음 장르 부문 후보·수상 (예상 1~3월)'], overdue: [] };
const PRED = { lists: [
  { date: '2026-11-22', days: 7, answers: { 100: { k: 100, hits: ['a'] } } },
  { date: '2026-11-29', days: 0, answers: { 50: { k: 50, hits: [] }, 100: { k: 100, hits: [] } } },
] };

test("곧 발표 줄: 달력 앞 2줄만, 늦어진 발표가 있으면 ⚠️ 한 줄 따로", () => {
  const items = briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [] }, calendar: CAL });
  const cal = items.find(i => i.kind === 'calendar');
  assert.match(cal.text, /음악취향Y 올해의 신인 \(예상 12~1월\)/);
  assert.match(cal.text, /IZM/);
  assert.doesNotMatch(cal.text, /한대음/);
  assert.equal((cal.text.match(/곧 발표/g) || []).length, 1);   // 머리말은 한 번만
  assert.equal(items.some(i => i.kind === 'overdue'), false);
  const late = briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [] },
    calendar: { ...CAL, overdue: [{ label: 'CJ 튠업', window: ['2026-09-01', '2026-10-31'] }] } });
  const od = late.find(i => i.kind === 'overdue');
  assert.match(od.text, /^⚠️/);
  assert.match(od.text, /CJ 튠업/);
  assert.equal(od.tone, 'warn');
  assert.equal(briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [] }, calendar: null }).some(i => i.kind === 'calendar'), false);
});

test("예측 명단 줄: 가장 최근 명단의 '고정 N일째 · 적중 M', 앞으로 검증으로", () => {
  const f = briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [] }, predictions: PRED }).find(i => i.kind === 'forward');
  assert.match(f.text, /예측 명단 고정 0일째 · 적중 0/);
  assert.equal(f.go.href, '#/verify/forward');
  assert.equal(briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [] }, predictions: { lists: [] } }).some(i => i.kind === 'forward'), false);
});

test("검수 '오늘 먼저 볼' 줄: 확인할 것 글의 프로그램 코드(hello_rookie_applicant)를 읽기 쉬운 이름으로 (2026-11-29)", async () => {
  const { todayRowHtml } = await import('../../docs/app/review_data.js');
  const html = todayRowHtml({ today_order: '1', team_key: 'a', display_name: '아토', reason: 'established', reason_label: '기성 의심',
    detail: '가장 이른 기록 2018-07-31 — 우리 신호(선정·지원 hello_rookie_applicant) 2018-07-31', summary: '', evidence_url: '' }, null);
  assert.doesNotMatch(html, /hello_rookie_applicant/);
  assert.match(html, /헬로루키 응모/);
});

// 공연장 종류·크기 확인(venue_type) 줄 — 이름은 공연장 페이지로, 판단 도움말은 메모에 종류·수용 인원
import { subjectHref as subjectHref2, verdictHelp as verdictHelp2 } from '../../docs/app/review_data.js';
test('공연장 종류·크기 확인 줄: 공연장 페이지 링크 · 메모 도움말', () => {
  assert.equal(subjectHref2({ team_key: 'venue_type:Club 빵', display_name: 'Club 빵' }), '#/venue/Club%20%EB%B9%B5');
  assert.match(verdictHelp2("venue_type"), /메모에 종류/);
});

test('현황 브리핑: 줄 글 안의 팀 이름이 바로 링크, 팀으로 가는 \'팀 보기\' 단추는 없음 (이름 = 링크)', () => {
  const items = briefItems({ alerts: ALERTS, health: HEALTH, review: REVIEW });
  const html = briefHtml(items);
  assert.match(html, /<a class="hb-name" href="#\/team\/c">씨<\/a>/);       // 오른 팀
  assert.match(html, /<a class="hb-name" href="#\/team\/a">에이<\/a>/);     // 새 수상·선정 이름들도 각각
  assert.match(html, /<a class="hb-name" href="#\/team\/e">이<\/a>/);
  assert.doesNotMatch(html, /팀 보기 →/);
  assert.match(html, /모두 보기 →/);                                         // 여러 팀이면 알림 모음으로 가는 단추는 그대로
  assert.match(html, /검수하기 →/);
});
