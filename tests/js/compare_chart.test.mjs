// 팀 비교 그래프 그리기 — 자리 계산(사건 표식 줄·선 끝 이름) (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { markerRows, spreadLabels } from '../../docs/app/components/compare_chart.js';

test('사건 표식: 가까우면 다음 줄, 멀면 첫 줄로 돌아옴', () => {
  assert.deepEqual(markerRows([10, 20, 30, 100, 110]), [0, 1, 2, 0, 1]);
  assert.deepEqual(markerRows([10, 50, 90]), [0, 0, 0]);
  assert.deepEqual(markerRows([]), []);
});

test('사건 표식: 줄이 다 차면 가장 오래 비어 있던 줄', () => {
  assert.deepEqual(markerRows([0, 5, 10, 15], 24, 3), [0, 1, 2, 0]);
});

test('선 끝 이름: 겹치지 않게 간격을 벌리고, 아래로 넘치면 위로 당김', () => {
  assert.deepEqual(spreadLabels([100, 102, 200], 0, 300, 14), [100, 114, 200]);
  assert.deepEqual(spreadLabels([295, 296], 0, 300, 14), [286, 300]);
  assert.deepEqual(spreadLabels([], 0, 300), []);
});
