// 상세 화면 틀 통일 (2026-12-01 계획 ⑤) — 팀·공연장·페스티벌·도시가 같은 머리(이름·사실 줄·단추·숫자 칸)와 같은 탭 순서 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  DETAIL_TAB_ORDER, copyLinkButtonHtml, detailHeadHtml, factsHtml, followsDetailTabOrder, statTilesHtml,
} from '../../docs/app/components/detail_head.js';
import { cityFacts, cityStats, festivalFacts, festivalStats, venueFacts, venueStats } from '../../docs/app/detail_stats.js';
import { TEAM_TABS, VENUE_TABS } from '../../docs/app/state.js';
import { TEAM_TAB_LABELS, VENUE_TAB_LABELS } from '../../docs/app/tab_labels.js';

const tiles = html => (html.match(/class="ks-tile"/g) || []).length;

test('숫자 칸: 팀 머리와 같은 칸 모양(ks-tile) · 값이 없으면 — · 칸 수를 grid 에 알림', () => {
  const html = statTilesHtml([
    { label: '최근 12개월 공연', value: '165일', sub: '같은 날 = 1일' },
    { label: '발굴 주목도', value: null, sub: '자료 없음', tip: '0~100' },
    { label: '다가오는 공연', value: '3일', sub: '앞으로' },
  ]);
  assert.equal(tiles(html), 3);
  assert.match(html, /class="team-keystats dh-stats"/);
  assert.match(html, /--dh-cols:3/);
  assert.match(html, /<strong class="ks-value">165일<\/strong>/);
  assert.match(html, /—/);
  assert.equal(statTilesHtml([]), '');
  assert.match(statTilesHtml([{ label: 'a', value: '1' }], { extraHtml: '<div class="ks-plats"></div>' }), /ks-plats/);
});

test('사실 줄: 이름표 + 값, 빈 값은 뺌', () => {
  const html = factsHtml([{ label: '종류', html: '라이브클럽' }, { label: '지역', html: '' }, { label: '크기', html: '소형' }]);
  assert.equal((html.match(/class="team-fact"/g) || []).length, 2);
  assert.match(html, /<span class="team-fact-lbl">종류<\/span>라이브클럽/);
  assert.equal(factsHtml([]), '');
});

test('머리: 큰 이름(h1, escape) · 꼬리표 · 사실 줄 · 오른쪽 단추 줄 · 아래 숫자 칸', () => {
  const html = detailHeadHtml({
    kind: 'venue', name: '클럽 <빵>', badgesHtml: '<span class="b">폐업</span>',
    factsHtml: factsHtml([{ label: '종류', html: '라이브클럽' }]),
    actions: ['<button class="btn">☆ 담기</button>', '', copyLinkButtonHtml()],
    statsHtml: statTilesHtml([{ label: 'x', value: '1' }]),
  });
  assert.match(html, /data-detail-kind="venue"/);
  assert.match(html, /<h1 class="action-banner-title dh-name">클럽 &lt;빵&gt;<\/h1>/);
  assert.ok(html.indexOf('폐업') > html.indexOf('<h1'));
  assert.match(html, /<div class="action-banner-btns dh-actions">[\s\S]*☆ 담기[\s\S]*링크 복사/);
  assert.ok(html.indexOf('ks-tile') > html.indexOf('dh-actions'), '숫자 칸은 머리 아래');
});

test('링크 복사 단추', () => {
  assert.match(copyLinkButtonHtml(), /<button type="button" class="btn" data-copy-link[^>]*>링크 복사<\/button>/);
});

test('탭 순서: 개요 → 공연 → 출연 팀 → 사건 → 그 대상만의 것 (팀·공연장 같은 순서, 같은 말)', () => {
  assert.deepEqual(DETAIL_TAB_ORDER.slice(0, 4), ['overview', 'gigs', 'teams', 'events']);
  assert.deepEqual(TEAM_TABS, ['overview', 'gigs', 'events', 'videos', 'score', 'network', 'precedents']);
  assert.deepEqual(VENUE_TABS, ['overview', 'gigs', 'teams', 'flow']);
  assert.ok(followsDetailTabOrder(TEAM_TABS));
  assert.ok(followsDetailTabOrder(VENUE_TABS));
  assert.equal(followsDetailTabOrder(['overview', 'teams', 'gigs']), false);
  assert.equal(TEAM_TAB_LABELS.gigs, VENUE_TAB_LABELS.gigs, "'공연' 탭 이름이 같다");
  assert.equal(TEAM_TAB_LABELS.overview, VENUE_TAB_LABELS.overview);
});

const VENUE = {
  tier: 'M', capacity: 180, city: '서울', type: 'livehouse', genres: [], upcoming_nights: 3, later_winners_total: 56,
  discovery: { score: 51.04, nights_12m: 165 },
};

test('공연장 숫자 칸: 최근 12개월 공연 · 발굴 주목도 · 다가오는 공연 (머리 알약에 있던 예정 일수를 칸으로)', () => {
  const s = venueStats(VENUE, { asOf: '2026-12-01' });
  assert.deepEqual(s.map(x => x.label), ['최근 12개월 공연', '발굴 주목도', '다가오는 공연']);
  assert.equal(s[0].value, '165일');
  assert.equal(s[1].value, '51.0');
  assert.equal(s[2].value, '3일');
  const major = venueStats({ map_only: 'kopis_major', major_nights: 12, major_upcoming_nights: 2, discovery: { score: null, nights_12m: 0 } });
  assert.equal(major[0].label, '대형 공연(KOPIS)');
  assert.equal(major[1].value, null);
});

test('공연장 사실 줄: 종류 · 지역 · 크기(수용) — 장르는 꼬리표로', () => {
  const f = venueFacts(VENUE, { typeLabel: '라이브클럽', sizeLabel: '중형', place: '서울 마포구' });
  assert.deepEqual(f.map(x => x.label), ['종류', '지역', '크기']);
  assert.match(f[2].html, /중형 · 수용 약 180명/);
});

const FEST = {
  kind: 'lineup', teams_total: 120,
  editions: { 2025: { date: '2025-10-01', venue: '올림픽공원', later_winners_total: 4 }, 2026: { date: '2026-10-01', upcoming: true, venue: '난지 (주소)' } },
};

test('페스티벌 숫자 칸: 회차 · 누적 출연 · 그 뒤 수상·선정 / 사실 줄: 종류 · 최근 회차', () => {
  const s = festivalStats(FEST);
  assert.deepEqual(s.map(x => x.label), ['회차', '누적 출연', '그 뒤 수상·선정']);
  assert.equal(s[0].value, '2개');
  assert.match(s[0].sub, /예정 1개 포함/);
  assert.equal(s[2].value, '4팀');
  const f = festivalFacts(FEST, { kindLabel: '공식 라인업' });
  assert.deepEqual(f.map(x => x.label), ['종류', '최근 회차']);
  assert.match(f[1].html, /2026 · 난지/);
});

const CITY = { nights: 200, upcoming_nights: 5, venues_with_gigs: 12, venues_master: 30, teams_1y: 80, first_stage_teams_1y: 9, first_stage_teams: 40, later_winners_total: 7, top_venues: [['오래된 클럽', 50]] };

test('도시 숫자 칸 4개 (나중에 상 받은 팀 수는 아래 블록 제목에 그대로) / 사실 줄: 시·도 · 대표 공연장', () => {
  const s = cityStats(CITY);
  assert.deepEqual(s.map(x => x.label), ['공연장', '공연 날짜', '최근 1년 출연', '첫 무대 신인']);
  assert.equal(s[0].value, '12곳');
  assert.match(s[1].sub, /예정 5일/);
  const f = cityFacts(CITY, { sido: '전북' });
  assert.deepEqual(f.map(x => x.label), ['시·도', '대표 공연장']);
  assert.match(f[1].html, /href="#\/venue\/%EC%98%A4%EB%9E%98%EB%90%9C%20%ED%81%B4%EB%9F%BD"/);
});
