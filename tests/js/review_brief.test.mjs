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
  assert.equal(lines[0], 'team_key,display_name,reason,reason_label,verdict,verdict_label,memo,detail,checked_at');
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

test('현황 브리핑: 이상 없으면 데이터 줄은 "정상" 한 줄, 알림이 없으면 그 줄은 빠짐', () => {
  const items = briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [], summaryLabel: '수집 정상' }, review: null });
  assert.deepEqual(items.map(i => i.kind), ['data']);
  assert.match(items[0].text, /수집 정상/);
  const html = briefHtml(items, { asOf: '2026-11-28' });
  assert.match(html, /<h1[^>]*>지금 확인할 것<\/h1>/);
  assert.match(html, /2026-11-28/);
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
