// 등급·크기 용어 통일 (docs/terms_audit_2026-11-29.md) — 'S급·M급·S등급' 대신 뜻이 바로 읽히는 말, 숫자는 말풍선 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  VENUE_SIZE, venueSizeLabel, venueSizeTip, venueSizeLong, venueSizeUpTo,
  OUTCOME_GRADE, gradeLabel, easyText,
} from '../../docs/app/easy_terms.js';
import { gradeBadgeHtml, ROLE_META } from '../../docs/app/ui.js';

test('공연장 크기: 소형·중형·대형·초대형 — 글자 등급 없이, 숫자는 말풍선 글로', () => {
  assert.deepEqual(Object.keys(VENUE_SIZE), ['S', 'M', 'L', 'XL']);
  assert.deepEqual(['S', 'M', 'L', 'XL'].map(k => venueSizeLabel(k)), ['소형', '중형', '대형', '초대형']);
  assert.equal(venueSizeLabel('s'), '소형');
  assert.equal(venueSizeLabel(''), '크기 모름');
  assert.equal(venueSizeLabel('?'), '크기 모름');
  assert.equal(venueSizeTip('S'), '소형 공연장 — 수용 150명 이하');
  assert.equal(venueSizeTip('XL'), '초대형 공연장 — 수용 1,001명 이상');
  assert.equal(venueSizeLong('M'), '중형 (151~400명)');
  assert.equal(venueSizeUpTo('M'), '중형 이하');
  assert.equal(venueSizeUpTo('S'), '소형만');
  for (const k of Object.keys(VENUE_SIZE)) assert.doesNotMatch(venueSizeLabel(k), /[SMLX]|급/);
});

test('수상·선정 등급: 최상위 상·주요 상·일반 상 — 검증 화면은 코드(S·A·B) 같이', () => {
  assert.deepEqual(['S', 'A', 'B'].map(k => OUTCOME_GRADE[k].label), ['최상위 상', '주요 상', '일반 상']);
  assert.equal(gradeLabel('s'), '최상위 상');
  assert.equal(gradeLabel('A', { withCode: true }), '주요 상 (A)');
  assert.equal(gradeLabel('Z'), '');
  assert.match(OUTCOME_GRADE.S.tip, /한대음 올해의 신인/);
});

test('등급 배지: 글자 한 개 대신 말, 말풍선에 뜻 · 검증 화면용 코드 함께', () => {
  const html = gradeBadgeHtml('S');
  assert.match(html, />최상위 상</);
  assert.match(html, /class="grade-badge grade-S"/);
  assert.doesNotMatch(html, /S등급/);
  assert.match(gradeBadgeHtml('A', { withCode: true }), />주요 상 \(A\)</);
  assert.equal(gradeBadgeHtml(''), '');
});

test('자료 파일 글의 옛 표기도 화면에서 바뀜: (L급) · S등급 · S·A등급', () => {
  assert.equal(easyText('큰 공연장 첫 출연 — 롤링홀 (L급)'), '큰 공연장 첫 출연 — 롤링홀 (대형)');
  assert.equal(easyText('잠실 (XL급)'), '잠실 (초대형)');
  assert.equal(easyText('S등급 수상'), '최상위 상 수상');
  assert.equal(easyText('큰 상·선정(S·A등급)'), '큰 상·선정(최상위·주요 상)');
});

test("역할 꼬리표: '맥락' 대신 '보조'(큰 매거진 — 약하게 반영)", () => {
  assert.equal(ROLE_META.context.label, '보조');
  assert.equal(ROLE_META.context.timelineLabel, '보조');
  assert.doesNotMatch(JSON.stringify(ROLE_META), /맥락/);
});

test('사건 기록 글의 등급 코드: CJ 튠업 (S) → CJ 튠업 (최상위 상)', async () => {
  const { easyEventText } = await import('../../docs/app/easy_terms.js');
  assert.equal(easyEventText('CJ 튠업 (S)', {}), 'CJ 튠업 (최상위 상)');
  assert.equal(easyEventText('뮤즈온 최종 (A)', {}), '뮤즈온 최종 (주요 상)');
  assert.equal(easyEventText('Club FF (S급 아님)', {}), 'Club FF (소형 아님)');
});
