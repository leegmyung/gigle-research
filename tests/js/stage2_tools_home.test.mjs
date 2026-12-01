// 메뉴 A안 2단계 — 도구·홈 겹침 정리 (docs/ux/2026-12-01/ia/ia_audit.md 2-1 D1~D4 · 2-2 B1~B3) (node --test)
// 같은 목록은 한 곳만 진짜(내 목록·알림·공연 일정), 홈은 3~5줄 맛보기 + '모두 보기 →' 하나(필터가 걸린 주소)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { appState, legacyToNew, parseHash } from '../../docs/app/state.js';
import { homeLayoutHtml, HOME_ORDER } from '../../docs/app/home_layout.js';
import { briefHtml } from '../../docs/app/home_brief.js';
import { scoreRanks } from '../../docs/app/cand_row.js';
import { MINE_NEWS_LINES, mineAlertNoteHtml, mineNewsCardHtml } from '../../docs/app/mine_news.js';
import { HOME_GIGS_HREF, HOME_UPCOMING_LINES, homeUpcomingHtml, upcomingWithinDays } from '../../docs/app/home_upcoming.js';

const ALERTS_SRC = readFileSync(new URL('../../docs/app/views/alerts.js', import.meta.url), 'utf8');
const count = (html, re) => (html.match(re) || []).length;

// ---------- (1) 알림 = 받은 알림만, 알림 규칙 → 내 목록 ----------
test('옛 알림 규칙 주소 #/alerts?tab=rules → #/mine?tab=filters (받은 알림 주소는 그대로)', () => {
  assert.equal(legacyToNew('alerts', 'tab=rules'), '#/mine?tab=filters');
  assert.equal(legacyToNew('alerts', 'tab=rules&mine=1'), '#/mine?tab=filters');
  assert.equal(legacyToNew('alerts', 'mine=1'), null);
  assert.equal(legacyToNew('alerts', 'type=all'), null);
  assert.equal(legacyToNew('alerts', ''), null);
});

test('브라우저에서 옛 알림 규칙 주소를 열면 내 목록 › 저장한 필터 탭이 뜸', () => {
  let replaced = null;
  globalThis.window = { location: { hash: '#/alerts?tab=rules' }, history: { replaceState: (_s, _t, u) => { replaced = u; } } };
  parseHash();
  assert.equal(replaced, '#/mine?tab=filters');
  assert.equal(appState.route, 'watchlist');
  assert.equal(appState.mineTab, 'filters');
});

test("알림 화면에 '알림 규칙' 탭·'내 목록 보기' 단추가 없음 (B1·B2) — 받은 알림 걸러보기는 그대로", () => {
  assert.doesNotMatch(ALERTS_SRC, /data-alerts-tab|알림 규칙|alerts-rules|data-rule-unsub|내 목록 보기 →/);
  assert.match(ALERTS_SRC, /btnAlertsMineOnly/, '관심 팀·구독 공연장만 걸러보기 유지');
  assert.match(ALERTS_SRC, /data-alert-type/, '종류 칩 유지');
});

test('내 목록 관심 팀 칸: 관심 팀 알림은 따로 규칙 없이 모인다는 안내 + 알림에서 내 것만 보기 (옛 알림 규칙 탭 문장 옮김)', () => {
  const html = mineAlertNoteHtml({ watchCount: 3, mineAlertCount: 7 });
  assert.match(html, /따로 규칙 없이/);
  assert.match(html, /href="#\/alerts\?mine=1"[^>]*>[^<]*7건/);
  assert.equal(mineAlertNoteHtml({ watchCount: 0, mineAlertCount: 0 }), '', '담은 팀이 없으면 안내 없음');
});

// ---------- (2) 내 목록 소식: 홈엔 맛보기 + 모두 보기 ----------
const ALERTS = {
  as_of: '2026-12-01',
  alerts: [
    { type: 'stage_up', team_key: 'a', name: '에이', text: '단계 상승', importance: 5, date: '2026-11-30', evidence: [] },
    { type: 'new_gig', team_key: 'b', name: '비', text: '새 공연', importance: 1, date: '2026-12-03', evidence: [{ venue: '클럽 하나' }] },
    { type: 'rank_jump', team_key: 'a', name: '에이', text: '순위 상승', importance: 4, date: '2026-11-29', evidence: [] },
    { type: 'spike', team_key: 'a', name: '에이', text: '언급 급증', importance: 3, date: '2026-11-28', evidence: [] },
    { type: 'peer_winner', team_key: 'c', name: '씨', text: '같은 무대', importance: 2, date: '2026-11-27', evidence: [] },
  ],
};

test('내 목록 소식 카드: 관심 팀·구독 공연장·저장한 조건 한 칸, 각각 3줄까지 + 그 탭으로 가는 모두 보기', () => {
  const html = mineNewsCardHtml({
    alertsData: ALERTS,
    watchKeys: new Set(['a', 'c']),
    subVenues: ['클럽 하나', '클럽 둘'],
    saved: [{ id: 'f1', name: '부산 록' }, { id: 'f2', name: '힙합' }, { id: 'f3', name: '갓 데뷔' }, { id: 'f4', name: '넷째' }],
  });
  assert.equal(MINE_NEWS_LINES, 3);
  assert.match(html, /<h2>내 목록 소식<\/h2>/);
  assert.match(html, /href="#\/mine"[^>]*>모두 보기 →/);
  assert.match(html, /href="#\/mine\?tab=venues"[^>]*>모두 보기 →/);
  assert.match(html, /href="#\/mine\?tab=filters"[^>]*>모두 보기 →/);
  assert.equal(count(html, /모두 보기 →/g), 3, '목록마다 하나씩만');
  const watchCol = html.slice(html.indexOf('data-mine-news="watch"'), html.indexOf('data-mine-news="venues"'));
  assert.equal(count(watchCol, /class="hmn-row"/g), 3, '관심 팀 소식 4건 중 3줄만');
  assert.match(watchCol, /href="#\/team\/a\/events">에이<\/a>/, '이름 = 링크');
  const savedCol = html.slice(html.indexOf('data-mine-news="saved"'));
  assert.equal(count(savedCol, /data-saved-apply=/g), 3, '저장한 조건도 3줄만');
  assert.match(savedCol, /외 1개/);
  assert.match(savedCol, /data-saved-slot="f1"/, '새로 맞은 팀 수는 뒤에 채움');
});

test('내 목록이 비었으면 카드 없음, 일부만 있으면 그 칸만', () => {
  assert.equal(mineNewsCardHtml({ alertsData: ALERTS, watchKeys: new Set(), subVenues: [], saved: [] }), '');
  const onlyVenue = mineNewsCardHtml({ alertsData: ALERTS, watchKeys: new Set(), subVenues: ['클럽 하나'], saved: [] });
  assert.match(onlyVenue, /data-mine-news="venues"/);
  assert.doesNotMatch(onlyVenue, /data-mine-news="watch"|data-mine-news="saved"/);
  assert.match(onlyVenue, /클럽 하나/);
});

// ---------- (3) 홈: 브리핑 중심, 카드는 맛보기 ----------
test('홈 순서: 지금 확인할 것 → 볼 신인 → 시작하기 → 차트 맛보기 → 다가오는 공연 → 내 목록 소식 (접힌 자세한 판 없음)', () => {
  assert.deepEqual(HOME_ORDER, ['brief', 'picks', 'onboarding', 'charts', 'upcoming', 'mineNews']);
  const html = homeLayoutHtml({ brief: '<B>', picks: '<P>', onboarding: '<O>', charts: '<C>', upcoming: '<U>', mineNews: '<M>', footer: '<F>',
    numbers: '<N>', alerts: '<A>', saved: '<S>', venueSubs: '<V>' });
  const seq = ['<B>', '<P>', '<O>', '<C>', '<U>', '<M>', '<F>'];
  for (let i = 1; i < seq.length; i += 1) assert.ok(html.indexOf(seq[i - 1]) < html.indexOf(seq[i]), seq[i]);
  assert.doesNotMatch(html, /<details|<N>|<A>|<S>|<V>/, '옛 칸(이번 주 숫자·알림 요약 접힘, 저장 필터·구독 공연장 따로)은 홈에 없음');
});

test("지금 확인할 것: 근거와 바로 가기가 같은 곳이면 단추 하나만 (B3 링크 2개 → 1개)", () => {
  const items = [
    { kind: 'review', tone: 'warn', text: '사람이 확인할 팀 3팀', evidence: { href: '#/review', label: '검수 목록' }, go: { href: '#/review', label: '검수하기' } },
    { kind: 'outcome', tone: 'focus', text: '새 수상 2건', evidence: { href: '#/alerts', label: '알림 근거' }, go: { href: '#/alerts?type=new_outcome', label: '모두 보기' } },
  ];
  const html = briefHtml(items);
  const review = html.slice(html.indexOf('data-brief="review"'), html.indexOf('data-brief="outcome"'));
  assert.equal(count(review, /<a /g), 1);
  assert.match(review, /검수하기 →/);
  const outcome = html.slice(html.indexOf('data-brief="outcome"'));
  assert.equal(count(outcome, /<a /g), 2, '다른 곳이면 둘 다');
});

test("지금 확인할 것 아래 '이번 주 숫자' 한 줄 (접힘에서 옮김)", () => {
  const html = briefHtml([], { numbersHtml: '<span>새 수상·선정 <strong>3</strong></span>' });
  assert.match(html, /class="hb-numbers[^"]*"[^>]*>이번 주 숫자 <span>새 수상·선정 <strong>3<\/strong><\/span>/);
  assert.doesNotMatch(briefHtml([]), /hb-numbers/);
});

const EV = (date, venue, rank = 1) => ({
  signal_date: date, venue, candidateTeams: [{ team_key: `t${rank}`, display_name: `팀${rank}`, rank, primary_genre: '' }], otherTeams: [],
});

test('다가오는 공연: 7일 안 무대만, 5줄 + 공연 일정(이번 주·후보 출연만)에서 모두 보기 하나, 더 보기 단추 없음 (D1)', () => {
  assert.equal(HOME_UPCOMING_LINES, 5);
  assert.equal(HOME_GIGS_HREF, '#/gigs?period=week&cand=1');
  const events = ['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-09']
    .map((d, i) => ({ ev: EV(d, `공연장${i}`, i + 1), hasWatched: i === 2, isSubVenue: false }));
  const within = upcomingWithinDays(events, '2026-12-01', 7);
  assert.equal(within.length, 7, '12-09는 7일 밖');
  const html = homeUpcomingHtml({ items: within, teamCount: 9 });
  assert.equal(count(html, /class="upcoming-row/g), 5);
  assert.match(html, /href="#\/gigs\?period=week&amp;cand=1"[^>]*>공연 일정에서 모두 보기 →/);
  assert.equal(count(html, /모두 보기 →/g), 1);
  assert.doesNotMatch(html, /btnMoreUpcoming|btnLessUpcoming|공연장·달력 보기/);
  assert.match(html, /관심 팀/, '관심 팀 무대 표시 유지');
  assert.equal(homeUpcomingHtml({ items: [], teamCount: 0 }), '');
});

// ---------- (4) 팀 목록 # = 늘 점수 순위 ----------
test('팀 목록 # 칸: 이름순으로 바꿔도 점수 순위 그대로 (같은 점수는 먼저 온 팀이 앞, 점수 없으면 맨 뒤)', () => {
  const list = [
    { team_key: 'b', display_name: '나', score: 5 },
    { team_key: 'a', display_name: '가', score: 9 },
    { team_key: 'c', display_name: '다', score: null },
    { team_key: 'd', display_name: '라', score: 5 },
  ];
  const ranks = scoreRanks(list);
  assert.deepEqual([...ranks.entries()], [['a', 1], ['b', 2], ['d', 3], ['c', 4]]);
  const byName = [...list].sort((x, y) => x.display_name.localeCompare(y.display_name));
  assert.deepEqual(byName.map(r => ranks.get(r.team_key)), [1, 2, 4, 3]);
});

// ---------- (2) 팀 목록 '내 조건': 불러오기만 5개 + 내 목록에서 모두 보기 (D2) ----------
import { renderPresetRowHtml } from '../../docs/app/components/cand_filters.js';

test("팀 목록 '내 조건': 불러오기 단추 5개까지 + '내 목록에서 모두 보기 →' 하나 (고치기·지우기는 내 목록)", () => {
  const st = { cfg: { genre: '', branches: ['공연', '선정·지원', '발매', '큐레이션'] }, candPreset: '', candReleaseMonths: 0, candStage: '',
    candRegion: '', candMove: '', candQuery: '', candCity: '', candTier: '', candGenreInf: '', candView: '' };
  const saved = Array.from({ length: 7 }, (_, i) => ({ id: `f${i}`, name: `조건${i}`, hash: `#/teams?x=${i}` }));
  const html = renderPresetRowHtml({ appState: st, counts: {}, saved, currentHash: '#/teams?x=6' });
  assert.equal(count(html, /data-saved-apply=/g), 6, '5개 + 지금 걸린 조건(6번째 이후라도) 하나');
  assert.match(html, /data-saved-apply="f6"[^>]*aria-pressed="true"/);
  assert.match(html, /href="#\/mine\?tab=filters"[^>]*>내 목록에서 모두 보기 →/);
  assert.doesNotMatch(html, /data-saved-rename|data-saved-remove/);
  const few = renderPresetRowHtml({ appState: st, counts: {}, saved: saved.slice(0, 2) });
  assert.equal(count(few, /data-saved-apply=/g), 2);
  assert.match(few, /내 목록에서 관리 →/, '5개 이하면 관리 링크');
});
