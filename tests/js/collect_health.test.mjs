// 수집 현황 판정 규칙 — 0건·급감 (docs/app/collect_health.js, node --test)
// 2026-11-30: 상상마당·지역 공연은 잘 돌았는데 새 행이 0개라 '0건'으로, 새 글만 받는 웹진은 '급감'으로 잘못 경고됐다.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isRunDropped, isRunZeroAlarm } from '../../docs/app/collect_health.js';

test('잘 돈 실행(ran)의 새 행 0개는 0건 경고가 아님', () => {
  assert.equal(isRunZeroAlarm({ table: 'raw_kr_gig', source: 'sangsangmadang', rows: 0, ran: true }), false);
});

test('매일 받는 표의 빈 파일(ran 표시 없음)은 여전히 0건 경고', () => {
  assert.equal(isRunZeroAlarm({ table: 'raw_kr_gig', source: 'indiego', rows: 0 }), true);
  assert.equal(isRunZeroAlarm({ table: 'raw_kr_gig', source: 'indiego', rows: 3 }), false);
  assert.equal(isRunZeroAlarm({ table: 'raw_artist_profile', source: 'instagram', rows: 0 }), false);   // 증분 표는 이 규칙 밖
  assert.equal(isRunZeroAlarm(null), false);
});

test('급감: 기준(prev_rows)이 없으면 판정 안 함, 있으면 20행 이상에서 30% 미만', () => {
  assert.equal(isRunDropped({ table: 'raw_press', rows: 4, prev_rows: null }), false);
  assert.equal(isRunDropped({ table: 'raw_kr_gig', rows: 50, prev_rows: 400 }), true);
  assert.equal(isRunDropped({ table: 'raw_kr_gig', rows: 150, prev_rows: 400 }), false);
  assert.equal(isRunDropped({ table: 'raw_kr_gig', rows: 1, prev_rows: 10 }), false);
  assert.equal(isRunDropped({ table: 'raw_artist_profile', rows: 1, prev_rows: 400 }), false);
});
