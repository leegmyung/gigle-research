// 첫 화면 먼저 그리기 (docs/app/first_paint.js) — 미리 만든 홈·발굴 화면을 DB 엔진 전에 보여 주고, 엔진 결과와 맞춰 본다 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  FP_VERSION, routeForHash, fpUsable, fpListed, normText, fpSignature, diffSignatures,
} from '../../docs/app/first_paint.js';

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
