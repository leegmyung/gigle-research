// 공연장 개요의 같은 숫자 정돈 (docs/app/venue_overview.js) — 2026-11-29: '첫 무대 신인 25%'·'53팀'이 질문 상자·머리 숫자·아래 블록에 세 번 → 질문 상자에만 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { firstTimerCardHtml, headKpiHtml } from '../../docs/app/venue_overview.js';

const PROFILE = {
  teams_1y: 361, first_timers_1y: 92, first_timer_share_1y: 0.2548, later_winners_total: 53,
  discovery: { score: 52.2, nights_12m: 167 },
};

test('머리 숫자 칸: 질문 상자와 겹치는 첫 무대 비율·수상 전에 선 팀은 빼고, 공연 수·발굴 주목도 2칸', () => {
  const html = headKpiHtml(PROFILE, { asOf: '2026-11-29' });
  assert.equal((html.match(/class="venue-kpi-card"/g) || []).length, 2);
  assert.match(html, /최근 12개월 공연/);
  assert.match(html, /167일/);
  assert.match(html, /발굴 주목도/);
  assert.match(html, /52\.2/);
  assert.doesNotMatch(html, /첫 무대 신인 비율|수상·선정 전에 선 팀|361팀 중/);
});

test('첫 출연 비율 블록: 큰 숫자·"361팀 중 92팀" 줄은 빼고 막대·성격 꼬리표·설명만 (숫자는 질문 상자에)', () => {
  const html = firstTimerCardHtml(PROFILE, '우리 데이터의 첫 공연이 여기였던 팀');
  assert.match(html, /venue-share-bar/);
  assert.match(html, /aria-label="첫 출연 비율 25%"/);   // 막대가 무엇인지는 읽어 줌
  assert.match(html, /신인·기성 혼합 무대/);
  assert.doesNotMatch(html, /venue-share-pct|361팀 중|92팀/);
  assert.match(html, /우리 데이터의 첫 공연이 여기였던 팀/);
});

test('첫 출연 비율 블록: 최근 1년 출연이 없으면 막대 없이 안내만', () => {
  const html = firstTimerCardHtml({ teams_1y: 0, first_timer_share_1y: null });
  assert.doesNotMatch(html, /venue-share-bar/);
  assert.match(html, /기록 없음/);
});
