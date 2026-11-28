// 검증 첫 화면 한 장 요약 + 질문형 탭 묶음 (docs/app/verify_summary.js) — 2026-11-29 '이 점수 믿을 만한가'를 1분 안에 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { VERIFY_GROUPS, groupedPages, verifySummary, verifySummaryHtml } from '../../docs/app/verify_summary.js';

const AUDIT = {
  base: { rows: 25059, hits: 109, auc_v2: 0.8656, hits50_v2: 32,
    auc_v2_by_cutoff: { '2023-01-01': 0.9, '2023-07-01': 0.87, '2024-01-01': 0.84, '2024-07-01': 0.83, '2025-01-01': 0.85, '2025-07-01': 0.89 } },
  D_untargeted_debut: { auc_v2: 0.8467, auc_cv: 0.8557 },
};
const FEST = { awards: { auc_v2: 0.8412, auc_cv: 0.8526 }, festival: { auc_v2: 0.8621, auc_cv: 0.8786 } };
const PRED = { lists: [{ date: '2026-11-29', days: 0, answers: { 50: { k: 50, hits: [] }, 100: { k: 100, hits: [] } } }] };

test('요약 숫자: 기대 성능 범위 · 두 지표(자료 파일) · 무작위 대비 배수 · 앞으로 검증 일수', () => {
  const s = verifySummary({ audit: AUDIT, festival: FEST, predictions: PRED });
  assert.equal(s.expected, '0.80~0.85');
  assert.equal(s.awards, '0.841');
  assert.equal(s.festival, '0.862');
  assert.equal(s.top50Hits, 32);
  // 무작위 기대 = 50 × 기준일 6개 × 정답 109 ÷ 후보 25,059 ≈ 1.3팀 → 약 25배
  assert.equal(s.randomExpected, '1.3');
  assert.equal(s.timesRandom, 25);
  assert.equal(s.forwardDays, 0);
  assert.equal(s.forwardHits, 0);
  assert.equal(s.limits.length, 3);
  assert.match(s.limits.join(' '), /0\.847/);   // 같은 기준 판 숫자도 자료에서
});

test('요약 상자: 한 장에 결론 · 숫자 4칸 · 한계 3줄 · 문서는 INDEX 주제 묶음으로', () => {
  const html = verifySummaryHtml(verifySummary({ audit: AUDIT, festival: FEST, predictions: PRED }));
  assert.match(html, /이 점수, 믿을 만한가/);
  assert.match(html, /0\.80~0\.85/);
  assert.match(html, /0\.841/);
  assert.match(html, /0\.862/);
  assert.match(html, /약 25배/);
  assert.match(html, /고정 0일째/);
  assert.equal((html.match(/class="vs-kpi"/g) || []).length, 4);
  assert.equal((html.match(/<li class="vs-limit">/g) || []).length, 3);
  assert.match(html, /docs\/INDEX\.md#/);
  assert.match(html, /href="#\/verify\/forward"/);
});

test('자료 파일이 없으면 그 칸은 —, 상자는 그대로', () => {
  const s = verifySummary({});
  assert.equal(s.awards, '—');
  assert.equal(s.timesRandom, null);
  assert.equal(s.forwardDays, null);
  const html = verifySummaryHtml(s);
  assert.match(html, /0\.80~0\.85/);
  assert.match(html, /—/);
});

test('질문형 탭 묶음 4개: 점수가 맞나 / 데이터가 깨끗한가 / 출처별 성적 / 앞으로 맞는지 — 탭 id·주소는 그대로', () => {
  assert.deepEqual(VERIFY_GROUPS.map(g => g.label), ['점수가 맞나', '데이터가 깨끗한가', '출처별 성적', '앞으로 맞는지']);
  const pages = [
    { id: 'backtest', href: '#/verify/backtest' }, { id: 'forward', href: '#/verify/forward' }, { id: 'scorecard', href: '#/verify/scorecard' },
    { id: 'grades', href: '#/verify/grades' }, { id: 'signals', href: '#/verify/signals' }, { id: 'evidence', href: '#/verify/evidence' },
    { id: 'quality', href: '#/verify/quality' }, { id: 'sql', href: '#/verify/sql' },
  ];
  const g = groupedPages(pages);
  assert.deepEqual(g.map(x => x.pages.map(p => p.id)), [['backtest', 'signals', 'evidence'], ['quality', 'grades', 'sql'], ['scorecard'], ['forward']]);
  assert.equal(g.flatMap(x => x.pages).length, pages.length);   // 빠진 탭 없음
});
