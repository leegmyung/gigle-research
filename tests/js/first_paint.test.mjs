// 첫 화면 먼저 그리기 (docs/app/first_paint.js) — 미리 만든 홈·발굴 화면을 DB 엔진 전에 보여 주고, 엔진 결과와 맞춰 본다 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_VERSION, routeForHash, fpUsable, fpListed, normText, fpSignature, diffSignatures, personalState, onboardMetaHtml,
  shellRoute, shellHtml,
} from '../../docs/app/first_paint.js';
import { TEAM_TAB_LABELS, VENUE_TAB_LABELS } from '../../docs/app/tab_labels.js';
import { TEAM_TABS, VENUE_TABS } from '../../docs/app/state.js';
import { MINE_KEY, resetMineMemory } from '../../docs/app/mine_store.js';

test('먼저 그릴 화면: 기본 홈·발굴만 (주소에 조건이 붙으면 안 함)', () => {
  for (const h of ['', '#', '#/', '#/home']) assert.equal(routeForHash(h), 'home', h);
  assert.equal(routeForHash('#/discover'), 'discover');
  assert.equal(routeForHash('#/discover?genre=%ED%9E%99%ED%95%A9'), null, '필터');
  assert.equal(routeForHash('#/home?as_of=2024-01-01'), null, '과거 기준일');
  assert.equal(routeForHash('#/discover/debut'), null, '다른 탭');
  assert.equal(routeForHash('#/team/pcr'), null);
});

const META = { generated_at: 'G1', data_end: '2026-11-29' };
const FP = {
  version: FP_VERSION, generated_at: 'G1', data_end: '2026-11-29',
  screens: { home: { html: '<section>홈</section>', signature: { brief: ['a'] } } },
};

test('미리 만든 화면을 써도 되나: 같은 랩 데이터·같은 기준일·그 화면이 있을 때만', () => {
  assert.equal(fpUsable(FP, META, 'home'), true);
  assert.equal(fpUsable(FP, META, 'discover'), false, '그 화면 없음');
  assert.equal(fpUsable({ ...FP, generated_at: 'G0' }, META, 'home'), false, '옛 데이터로 만든 것');
  assert.equal(fpUsable({ ...FP, data_end: '2026-11-28' }, META, 'home'), false);
  assert.equal(fpUsable({ ...FP, version: FP_VERSION + 1 }, META, 'home'), false, '모르는 판');
  assert.equal(fpUsable(FP, null, 'home'), false);
  assert.equal(fpUsable(null, META, 'home'), false);
});

test('보조 데이터를 다시 만든 뒤(extras_updated_at 바뀜)면 안 씀 — 검수 목록·알림이 바뀌었을 수 있음', () => {
  const meta = { ...META, extras_updated_at: 'E2' };
  assert.equal(fpUsable({ ...FP, extras_updated_at: 'E2' }, meta, 'home'), true);
  assert.equal(fpUsable({ ...FP, extras_updated_at: 'E1' }, meta, 'home'), false);
  assert.equal(fpUsable(FP, meta, 'home'), true, '칸이 없는 옛 파일은 generated_at 만 봄');
});

test('글자 정리: 공백·줄바꿈을 하나로', () => {
  assert.equal(normText('  가  나\n\n다 '), '가 나 다');
  assert.equal(normText(null), '');
});

// 가짜 DOM — querySelectorAll·textContent·getAttribute 만
function el(text = '', attrs = {}, children = {}) {
  return {
    textContent: text,
    getAttribute: k => (k in attrs ? attrs[k] : null),
    querySelector: sel => (children[sel] || [])[0] || null,
    querySelectorAll: sel => children[sel] || [],
  };
}

test('홈 서명: 확인할 것 문장 + 볼 신인(팀 주소·점수) — 담기 단추 글자는 안 봄', () => {
  const pick = (href, metric) => el('담기 ▶ 아무 글자', {}, { 'a.home-chart-team': [el('', { href })], '.home-chart-metric': [el(metric)] });
  const root = el('', {}, {
    '.home-brief .hb-text': [el(' 갑자기 오른 팀:  보이드 '), el('처음 큰 무대 12팀')],
    '.ux-weekly-picks .home-chart-row': [pick('#/team/a', '7.58점'), pick('#/team/b', '7.10점')],
  });
  assert.deepEqual(fpSignature(root, 'home'), {
    brief: ['갑자기 오른 팀: 보이드', '처음 큰 무대 12팀'],
    picks: ['#/team/a|7.58점', '#/team/b|7.10점'],
  });
});

test('발굴 서명: 프리셋 숫자 + 상위 20줄(팀 키·순위·점수)', () => {
  const row = (k, rank, score) => el('', { 'data-team-key': k }, {
    '.cand-rank-col': [el(String(rank))], '.cand-score-col': [el(` ${score} `)],
  });
  const rows = Array.from({ length: 25 }, (_, i) => row(`t${i}`, i + 1, (9 - i / 10).toFixed(2)));
  const root = el('', {}, {
    '.disc-preset-cnt': [el('84'), el('6,807')],
    '#candTbody tr[data-team-key]': rows,
  });
  const sig = fpSignature(root, 'discover');
  assert.deepEqual(sig.presets, ['84', '6,807']);
  assert.equal(sig.rows.length, 20);
  assert.equal(sig.rows[0], 't0|1|9.00');
});

test('서명 비교: 다른 칸 이름만 (미리 만든 쪽에 없는 칸은 안 봄)', () => {
  const a = { brief: ['x'], picks: ['p'] };
  assert.deepEqual(diffSignatures(a, { brief: ['x'], picks: ['p'] }), []);
  assert.deepEqual(diffSignatures(a, { brief: ['y'], picks: ['p'], extra: [1] }), ['brief']);
  assert.deepEqual(diffSignatures(a, { brief: ['x'] }), ['picks']);
  assert.deepEqual(diffSignatures(null, { brief: ['x'] }), []);
});

test('meta.extras 에 first_paint 가 있을 때만 받는다 (없는 파일 404 를 내지 않게)', () => {
  assert.equal(fpListed({ extras: ['team_cities', 'first_paint'] }), true);
  assert.equal(fpListed({ extras: ['team_cities'] }), false);
  assert.equal(fpListed({}), false);
  assert.equal(fpListed(null), false);
});

// 이미 담은 사람: 미리 만든 화면(빈 저장소로 뜬 것)에 '내 목록' 상태를 바로 반영 (2026-11-29)
function store(obj) {
  const m = new Map(obj ? [[MINE_KEY, JSON.stringify(obj)]] : []);
  return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)) };
}

test('내 목록 상태: 담은 팀 키와 처음 시작하기 3장 완료 여부', () => {
  resetMineMemory();
  const filter = { id: 'f1', name: '힙합', hash: '#/discover?genre=x', spec: {} };
  const st = personalState(store({ v: 1, teams: [{ team_key: 'pcr' }, { team_key: '칩포스트갱' }, 'broken'], venues: ['', 5], filters: [filter, { id: 'bad' }] }));
  assert.deepEqual([...st.watched].sort(), ['pcr', '칩포스트갱']);
  assert.deepEqual(st.done, { watch: true, filter: true, venue: false }, '진짜 화면과 같은 검사 — 깨진 항목은 안 셈');
  resetMineMemory();
  const empty = personalState(store(null));
  assert.equal(empty.watched.size, 0);
  assert.deepEqual(empty.done, { watch: false, filter: false, venue: false });
  resetMineMemory();
});

test('처음 시작하기 머리 글자: 완료 수만 바꿈 (링크는 그대로)', () => {
  const html = '완료 0 / 3 · 마치면 자동으로 사라집니다 · <a href="#/help">사용 안내</a>';
  assert.equal(onboardMetaHtml(html, 2, 3), '완료 2 / 3 · 마치면 자동으로 사라집니다 · <a href="#/help">사용 안내</a>');
});

// 팀·공연장 첫 진입: 엔진 전에 주소만으로 머리·탭 자리 (2026-11-29)
test('탭 글자는 화면과 같은 한 곳(tab_labels.js) — 탭 순서도 state.js 와 같음', () => {
  assert.deepEqual(Object.keys(TEAM_TAB_LABELS), TEAM_TABS);
  assert.deepEqual(Object.keys(VENUE_TAB_LABELS), VENUE_TABS);
});

test('뼈대를 그릴 주소: 팀·공연장 (탭은 알면 그 탭, 모르면 개요)', () => {
  assert.deepEqual(shellRoute('#/team/%ED%8F%AC%EC%A0%B8%EA%B5%B0%EB%8B%A8'), { kind: 'team', key: '포져군단', tab: 'overview' });
  assert.deepEqual(shellRoute('#/team/pcr/gigs'), { kind: 'team', key: 'pcr', tab: 'gigs' });
  assert.deepEqual(shellRoute('#/team/pcr/xyz'), { kind: 'team', key: 'pcr', tab: 'overview' });
  assert.deepEqual(shellRoute('#/venue/Club%20FF/flow'), { kind: 'venue', key: 'Club FF', tab: 'flow' });
  assert.equal(shellRoute('#/team/'), null);
  assert.equal(shellRoute('#/team/pcr?as_of=2024-01-01'), null, '조건 붙은 주소는 엔진을 기다림');
  assert.equal(shellRoute('#/home'), null);
  assert.equal(shellRoute('#/team/%E0%A4'), null, '깨진 주소');
});

test('팀 뼈대: 이름(주소 키 또는 담은 이름)·탭 7개(지금 탭 표시)·자리 막대, 글자는 escape', () => {
  const html = shellHtml({ kind: 'team', key: 'a<b', tab: 'gigs' }, '');
  assert.ok(html.includes('a&lt;b') && !html.includes('a<b'));
  for (const label of Object.values(TEAM_TAB_LABELS)) assert.ok(html.includes(`>${label}<`), label);
  assert.ok(/team-tab is-active"[^>]*>공연</.test(html), '지금 탭');
  assert.ok(html.includes('skeleton-wrap') && html.includes('data-fp-shell="team"'));
  assert.ok(shellHtml({ kind: 'team', key: 'pcr', tab: 'overview' }, 'PCR').includes('>PCR<'), '담아 둔 이름이 있으면 그것');
});

test('공연장 뼈대: 이름·탭 4개', () => {
  const html = shellHtml({ kind: 'venue', key: 'Club FF', tab: 'overview' }, '');
  assert.ok(html.includes('>Club FF<'));
  for (const label of Object.values(VENUE_TAB_LABELS)) assert.ok(html.includes(`>${label}<`), label);
  assert.ok(html.includes('data-fp-shell="venue"'));
});
