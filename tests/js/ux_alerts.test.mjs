// 알림 기본 보기 = 중요한 것만 (docs/ux_simplify_2026-11-28.md ⑤) — node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isImportantAlert } from '../../docs/app/views/today_alerts.js';

test('새 공연(300건)·이미 뜬 팀의 새 정답은 기본 보기에서 빼고, 발굴 신호만', () => {
  for (const type of ['stage_up', 'new_selection', 'blank_first_mention', 'big_venue_first', 'peer_winner', 'rank_jump', 'spike']) {
    assert.equal(isImportantAlert({ type }), true, type);
  }
  assert.equal(isImportantAlert({ type: 'new_gig' }), false);
  assert.equal(isImportantAlert({ type: 'new_outcome' }), false);
  assert.equal(isImportantAlert({}), false);
});

// 옛 정답을 오늘 되짚어 넣은 것(past_outcome, scripts/build_alerts.py) — 새 소식처럼 보이지 않게
import { mineNewsCardHtml } from '../../docs/app/mine_news.js';
// 2026-12-01 메뉴 A안 2단계: 홈 '알림 요약'은 없애고(알림 화면이 진짜) 관심 팀 소식은 홈 '내 목록 소식' 칸으로 — 같은 규칙을 거기서 검사
const homeNews = (data, keys) => mineNewsCardHtml({ alertsData: data, watchKeys: new Set(keys) });
import { easyAlertTypeLabel } from '../../docs/app/easy_terms.js';

test('과거 수상·선정 기록 추가: 기본 보기·홈 내 목록 소식에서 빠짐, 이름은 쉬운 말', () => {
  assert.equal(isImportantAlert({ type: 'past_outcome' }), false);
  const data = {
    as_of: '2026-11-28', types: {},
    alerts: [
      { type: 'past_outcome', team_key: 'cott', name: 'cott', date: '2021-05-01', found_on: '2026-11-28', text: 'CJ 튠업 (S등급)', stars: 5, importance: 5, evidence: [] },
      { type: 'stage_up', team_key: 'a', name: '에이', date: '2026-11-27', found_on: '2026-11-28', text: '첫 신호 → 여러 곳에서 보임', stars: 3, importance: 50, evidence: [] },
    ],
  };
  const html = homeNews(data, ['cott', 'a']);
  assert.doesNotMatch(html, /CJ 튠업/);
  assert.match(html, /에이/);
  assert.equal(easyAlertTypeLabel('past_outcome', {}), '과거 수상·선정 기록 추가');
});

// 큰 페스티벌 첫 출연(festival_first) — 옛 날짜는 past_festival_first(과거 기록 추가)로 기본 보기·홈 요약에서 빠짐
test('큰 페스티벌 첫 출연: 이름은 쉬운 말, 옛 기록 추가는 기본 보기·홈 내 목록 소식에서 빠짐', () => {
  assert.equal(easyAlertTypeLabel('festival_first', {}), '큰 페스티벌 첫 출연');
  assert.equal(easyAlertTypeLabel('past_festival_first', {}), '과거 큰 페스티벌 기록 추가');
  assert.equal(isImportantAlert({ type: 'festival_first' }), true);
  assert.equal(isImportantAlert({ type: 'past_festival_first' }), false);
  const data = {
    as_of: '2026-11-28', types: {},
    alerts: [
      { type: 'past_festival_first', team_key: 'old', name: '옛팀', date: '2023-08-04', found_on: '2026-11-28', text: '큰 페스티벌 첫 출연 — 펜타포트 2023', stars: null, importance: 5, evidence: [] },
      { type: 'festival_first', team_key: 'f', name: '에프', date: '2026-11-27', found_on: '2026-11-28', text: '큰 페스티벌 첫 출연 — 펜타포트 2026', stars: 4, importance: 55, evidence: [] },
    ],
  };
  const html = homeNews(data, ['old', 'f']);
  assert.doesNotMatch(html, /옛팀/);
  assert.match(html, /에프/);
});

// 알림 줄 글 겹침 줄이기 (2026-11-29 정리): 종류 꼬리표와 같은 앞말 · 오른쪽 날짜와 같은 '(늦게 확인 — 날짜 일)'은 글에서 뺌
test("알림 글: 종류 꼬리표와 같은 앞말('큰 공연장 첫 출연 — ')과 '(늦게 확인 — 날짜 일)'은 빼고 알맹이만", async () => {
  const { alertBodyText, alertDateText } = await import('../../docs/app/views/today_alerts.js');
  assert.equal(alertBodyText('큰 공연장 첫 출연 — 롤링홀 (대형)', '큰 공연장 첫 출연'), '롤링홀 (대형)');
  assert.equal(alertBodyText('큰 페스티벌 첫 출연 — 사운드 플래닛 2025', '과거 큰 페스티벌 기록 추가'), '큰 페스티벌 첫 출연 — 사운드 플래닛 2025', '꼬리표와 다르면 그대로');
  assert.equal(alertBodyText('cmyk 선정 (늦게 확인 — 2026-04-20 일)', '새 선정·지원'), 'cmyk 선정');
  assert.equal(alertBodyText('124위 → 19위 (+105)', ''), '124위 → 19위 (+105)');
  assert.equal(alertBodyText('', '새 공연'), '');
  // 늦게 확인된 건 오른쪽 날짜 줄이 '늦게 확인'으로 (글에서 뺀 말을 여기서 한 번)
  assert.equal(alertDateText({ date: '2026-04-20', found_on: '2026-11-29', late: true }), '발표 2026-04-20 · 늦게 확인 11-29');
  assert.equal(alertDateText({ date: '2022-05-24', found_on: '2026-11-28' }), '발표 2022-05-24 · 기록 추가 11-28');
});
