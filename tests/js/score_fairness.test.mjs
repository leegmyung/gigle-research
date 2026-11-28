// 점수 신뢰도 '같은 기준 판' 한 줄 (docs/score_leak_audit_2026-11-28.md, docs/data/score_leak_audit.json) — node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fairnessLine } from '../../docs/app/score_fairness.js';

const AUDIT = {
  base: { auc_v2: 0.8271, auc_cv: 0.8093 },
  D_untargeted_debut: { auc_v2: 0.7881, auc_cv: 0.7831 },
};

test('같은 기준 판과 지금 판을 나란히, 차이 이유 한 줄', () => {
  const line = fairnessLine(AUDIT);
  assert.match(line, /같은 기준 판 0\.788 \(교차 검증 0\.783\)/);
  assert.match(line, /지금 판 0\.827 \(교차 검증 0\.809\)/);
  assert.match(line, /정답 팀 위주로 받은 멜론 프로필/);
});

test('교차 검증 값이 없으면 v2만', () => {
  const line = fairnessLine({ base: { auc_v2: 0.8271 }, D_untargeted_debut: { auc_v2: 0.7881 } });
  assert.match(line, /같은 기준 판 0\.788 · 지금 판 0\.827/);
});

test('결과가 없거나 깨졌으면 빈 문자열', () => {
  assert.equal(fairnessLine(null), '');
  assert.equal(fairnessLine({}), '');
  assert.equal(fairnessLine({ base: { auc_v2: 'x' }, D_untargeted_debut: { auc_v2: 0.78 } }), '');
});

// 두 번째 검증 지표 — 수상·선정 판과 페스티벌 판 (docs/festival_outcome_test_2026-11-29.md, docs/data/festival_validation.json)
import { festivalLine, festivalShort } from '../../docs/app/score_fairness.js';

const FV = {
  awards: { auc_v2: 0.8681, auc_cv: 0.8836 },
  festival: { auc_v2: 0.8602, auc_cv: 0.8881, auc_gigs: 0.8563, pos: 99 },
};

test('페스티벌 판 한 줄: 두 판을 나란히, 공연 수만 기준선과 함께', () => {
  const line = festivalLine(FV);
  assert.match(line, /수상·선정 판 0\.868 \(교차 검증 0\.884\)/);
  assert.match(line, /페스티벌 판 0\.860 \(교차 검증 0\.888\)/);
  assert.match(line, /공연 수만 0\.856/);
});

test('홈 근거 줄용 짧은 페스티벌 판', () => {
  assert.equal(festivalShort(FV), '페스티벌 판 0.860');
});

test('페스티벌 판 결과가 없으면 빈 문자열', () => {
  assert.equal(festivalLine(null), '');
  assert.equal(festivalShort({}), '');
  assert.equal(festivalLine({ awards: { auc_v2: 0.86 }, festival: { auc_v2: 'x' } }), '');
});
