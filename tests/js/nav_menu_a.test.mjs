// 메뉴 A안 1단계 (docs/ux/2026-12-01/ia/ia_audit.md) — 왼쪽 메뉴 묶음 · 발굴→팀 · 새 주소(#/teams·#/scene·#/gigs) · 옛 주소 넘김 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { appState, buildHashUrl, legacyToNew, parseHash } from '../../docs/app/state.js';
import { routeBackLabel } from '../../docs/app/ui.js';
import { routeForHash } from '../../docs/app/first_paint.js';
import { HELP_MENUS } from '../../docs/app/help_content.js';
import { renderCandResultsBarHtml } from '../../docs/app/components/cand_filters.js';
import { renderVenueViewSwitch } from '../../docs/app/views/venue_list_parts.js';

const NAV_HTML = readFileSync(new URL('../../docs/dashboard.html', import.meta.url), 'utf8');
const navPart = NAV_HTML.slice(NAV_HTML.indexOf('<nav class="nav-list"'), NAV_HTML.indexOf('</nav>'));

/** 주소를 열었을 때 앱이 읽는 상태 (브라우저 대신 window 를 흉내) */
function openHash(hash) {
  let replaced = null;
  globalThis.window = {
    location: { hash },
    history: { replaceState: (_s, _t, url) => { replaced = url; globalThis.window.location.hash = url; } },
  };
  parseHash();
  return { replaced, route: appState.route, venuesTab: appState.venuesTab, candTab: appState.candTab };
}

// ---------- 옛 주소 → 새 주소 (저장해 둔 링크가 안 깨지게) ----------
test('옛 발굴 주소 #/discover → #/teams, 필터 주소 칸은 그대로 이어받음', () => {
  assert.equal(legacyToNew('discover', ''), '#/teams');
  assert.equal(legacyToNew('discover', 'genre=%ED%9E%99%ED%95%A9&preset=rising&sort=display_name&dir=asc'),
    '#/teams?genre=%ED%9E%99%ED%95%A9&preset=rising&sort=display_name&dir=asc');
  assert.equal(legacyToNew('candidates', 'region=non_seoul'), '#/teams?region=non_seoul');
  // 발굴 안 순위 화면은 예전처럼 차트로
  assert.equal(legacyToNew('discover', 'ctab=debut'), '#/charts/debut');
  assert.equal(legacyToNew('discover/rising', ''), '#/charts/rising');
});

test('옛 공연장 주소: /overview·/list → #/venues, /network → #/scene (쿼리 이어받음)', () => {
  assert.equal(legacyToNew('venues/overview', 'sido=%EB%B6%80%EC%82%B0'), '#/venues?sido=%EB%B6%80%EC%82%B0');
  assert.equal(legacyToNew('venues/list', 'view=map'), '#/venues?view=map');
  assert.equal(legacyToNew('venues/network', 'genre=x&sn_limit=250'), '#/scene?genre=x&sn_limit=250');
  assert.equal(legacyToNew('venues', 'vmode=network'), '#/scene');
  assert.equal(legacyToNew('venues', 'vmode=city&city=%EB%B6%80%EC%82%B0'), `#/city/${encodeURIComponent('부산')}`);
});

test('새 주소는 넘기지 않음', () => {
  for (const p of ['teams', 'scene', 'gigs', 'venues', 'compare', 'cities', 'festivals']) {
    assert.equal(legacyToNew(p, ''), null, p);
  }
  assert.equal(legacyToNew('teams', 'genre=x'), null);
  assert.equal(legacyToNew('venues', 'genre=x'), null, '장르가 걸려도 공연장 목록 그대로');
});

test('브라우저에서 옛 주소를 열면 새 주소로 바뀌고 같은 화면이 뜸', () => {
  const a = openHash('#/discover?hcity=%EB%B6%80%EC%82%B0');
  assert.equal(a.replaced, '#/teams?hcity=%EB%B6%80%EC%82%B0');
  assert.equal(a.route, 'candidates');
  assert.equal(appState.candCity, '부산', '필터가 살아 있음');

  const b = openHash('#/venues/network?sn_limit=250');
  assert.equal(b.replaced, '#/scene?sn_limit=250');
  assert.equal(b.route, 'venues');
  assert.equal(b.venuesTab, 'network');
  assert.equal(appState.sceneNetLimit, 250);

  const c = openHash('#/venues/list');
  assert.equal(c.replaced, '#/venues');
  assert.equal(c.venuesTab, 'overview');
});

test('새 주소 읽기·쓰기가 한 바퀴 돎: #/teams · #/scene · #/gigs · #/venues', () => {
  const t = openHash('#/teams?sort=display_name&dir=asc');
  assert.equal(t.replaced, null);
  assert.equal(t.route, 'candidates');
  assert.equal(t.candTab, 'all');
  assert.equal(buildHashUrl(), '#/teams?sort=display_name&dir=asc');

  const s = openHash('#/scene');
  assert.equal(s.route, 'venues');
  assert.equal(s.venuesTab, 'network');
  assert.equal(buildHashUrl(), '#/scene');

  const g = openHash('#/gigs');
  assert.equal(g.route, 'gigs');
  assert.equal(buildHashUrl(), '#/gigs');

  appState.cfg.genre = '록·밴드';
  const v = openHash('#/venues');
  assert.equal(v.venuesTab, 'overview');
  assert.match(buildHashUrl(), /^#\/venues\?/, '장르가 있어도 #/venues 로 (옛 /overview 꼬리 없이)');
  appState.cfg.genre = '';
});

// ---------- 왼쪽 메뉴 묶음 ----------
test('메뉴 = 홈 / 라이브러리 / 탐색 / 도구 / 관리, 항목 순서·주소가 A안 그대로', () => {
  const labels = [...navPart.matchAll(/class="nav-group-label">([^<]+)</g)].map(m => m[1].trim());
  assert.deepEqual(labels, ['라이브러리', '탐색', '도구', '관리']);
  const items = [...navPart.matchAll(/class="nav-link[^"]*" href="([^"]+)" data-route="([a-z]+)"[\s\S]*?class="nav-label">([^<]+)</g)]
    .map(m => [m[1], m[3]]);
  assert.deepEqual(items, [
    ['#/home', '홈'],
    ['#/teams', '팀'], ['#/venues', '공연장'], ['#/festivals', '페스티벌'], ['#/cities', '도시'],
    ['#/charts', '차트'], ['#/gigs', '공연 일정'], ['#/scene', '씬 지도'],
    ['#/compare', '비교'], ['#/mine', '내 목록'], ['#/alerts', '알림'],
    ['#/review', '검수'], ['#/verify/backtest', '검증'], ['#/verify/quality', '데이터 품질'],
  ]);
});

test('항목마다 아이콘 한 칸 + 이름 한 줄, 배지(내 목록 수·알림 수·검수 점) 자리 유지', () => {
  const links = navPart.match(/<a class="nav-link[\s\S]*?<\/a>/g) || [];
  assert.equal(links.length, 14);
  for (const a of links) assert.match(a, /<span class="nav-ico" aria-hidden="true">/);
  for (const id of ['navWatchCount', 'navAlertCount', 'navReviewDot', 'navWeightBadge', 'navHealthBadge']) {
    assert.match(navPart, new RegExp(`id="${id}"`), id);
  }
  assert.doesNotMatch(navPart, /navAdvToggle|검증 \(고급\)/, '접는 고급 묶음은 없앰');
  assert.doesNotMatch(navPart, /발굴/);
  const foot = NAV_HTML.slice(NAV_HTML.indexOf('nav-foot-links'));
  assert.match(foot, /사용 안내[\s\S]*진행판[\s\S]*용어 정리/);
});

test('사용 안내 메뉴 설명도 새 이름(팀 · 씬 지도 · 공연 일정 · 비교 · 데이터 품질)', () => {
  const byHref = new Map(HELP_MENUS.map(m => [m.href, m.label]));
  assert.equal(byHref.get('#/teams'), '팀');
  assert.ok(!HELP_MENUS.some(m => m.label === '발굴' || m.href === '#/discover'));
  for (const h of ['#/scene', '#/gigs', '#/compare', '#/verify/quality']) assert.ok(byHref.has(h), h);
});

// ---------- 이름: 발굴 → 팀 ----------
test("'← 이전 화면' 이름: 팀 목록에서 왔으면 '팀'", () => {
  appState.candTab = 'all';
  assert.equal(routeBackLabel('candidates'), '팀');
});

test('첫 화면 미리 그리기: #/teams 도 (옛 #/discover 도) 팀 목록 화면', () => {
  assert.equal(routeForHash('#/teams'), 'discover');
  assert.equal(routeForHash('#/discover'), 'discover');
  assert.equal(routeForHash('#/teams?genre=x'), null);
});

test("팀 목록에 '이름순' 정렬 단추 (점수순 ↔ 이름순)", () => {
  const base = {
    cfg: { genre: '', branches: ['공연', '선정·지원', '발매', '큐레이션'], period_days: 0, newcomer_years: 3, exclude_famous: true },
    candPreset: '', candReleaseMonths: 0, candStage: '', candRegion: '', candMove: '', candQuery: '',
    candCity: '', candTier: '', candGenreInf: '', candView: '', validGenres: [],
  };
  const scoreHtml = renderCandResultsBarHtml({ appState: { ...base, candSort: { col: 'score', dir: 'desc' } } });
  assert.match(scoreHtml, /data-cand-sort="score"[^>]*aria-pressed="true"[^>]*>점수순/);
  assert.match(scoreHtml, /data-cand-sort="display_name"[^>]*aria-pressed="false"[^>]*>이름순/);
  const nameHtml = renderCandResultsBarHtml({ appState: { ...base, candSort: { col: 'display_name', dir: 'asc' } } });
  assert.match(nameHtml, /data-cand-sort="display_name"[^>]*aria-pressed="true"/);
});

test('공연장 보기 전환은 표·지도만 — 씬은 메뉴의 씬 지도로', () => {
  const html = renderVenueViewSwitch('table');
  assert.doesNotMatch(html, /venues\/(list|network)|>씬</);
  assert.match(html, /href="#\/venues"[^>]*>표</);
});

// ---------- 공연 일정 #/gigs 필터 주소 (코디네이터 요청 2026-12-01) ----------
test('공연 일정 필터(#/gigs?period&sido&…)는 다른 곳에서 주소를 다시 써도 지워지지 않음', () => {
  const g = openHash('#/gigs?period=month&sido=%EB%B6%80%EC%82%B0&cand=1&zzz=1');
  assert.equal(g.route, 'gigs');
  assert.equal(appState.gigsQs, 'period=month&sido=%EB%B6%80%EC%82%B0&cand=1', '아는 키만');
  assert.equal(buildHashUrl(), '#/gigs?period=month&sido=%EB%B6%80%EC%82%B0&cand=1');
  // 화면(gigs.js)이 replaceState 로 필터를 바꾼 뒤 syncHash 가 불려도 새 필터가 남음
  globalThis.window.location.hash = '#/gigs?kind=fest&q=%EB%B0%B4%EB%93%9C';
  assert.equal(buildHashUrl(), '#/gigs?kind=fest&q=%EB%B0%B4%EB%93%9C');
  // 다른 화면 주소에는 안 붙음
  appState.route = 'today';
  assert.equal(buildHashUrl(), '#/home');
});
