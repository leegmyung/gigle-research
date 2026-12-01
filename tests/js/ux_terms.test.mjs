// 용어 다이어트 (docs/ux_simplify_2026-11-28.md ⑥) — 화면 글자만 쉬운 말로, 데이터 값(단계 번호·확신도 코드)은 그대로 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { genreConfidenceBadgeHtml, STAGE_META } from '../../docs/app/ui.js';

test('발굴 단계 이름: 백지·여러 갈래·선정·중간 정답 → 쉬운 말', () => {
  assert.equal(STAGE_META[0].label, '언급 전');
  assert.equal(STAGE_META[1].label, '첫 신호');
  assert.equal(STAGE_META[2].label, '여러 곳에서 보임');
  assert.equal(STAGE_META[3].label, '선정·수상 후보');
  assert.equal(STAGE_META[4].label, '졸업');
  for (const k of [0, 1, 2, 3]) {
    assert.doesNotMatch(STAGE_META[k].next, /갈래|정답|DMZ/, `단계 ${k} 다음 단계 설명`);
  }
});

test('장르 확신도 꼬리표: 추정·추정·약함·리뷰 → "추정" 하나 (말풍선에서 근거 구분)', () => {
  for (const conf of ['inferred', 'inferred_low', 'review']) {
    const html = genreConfidenceBadgeHtml('x', conf);
    assert.match(html, />추정</, conf);
    assert.doesNotMatch(html, /추정·약함|>리뷰</, conf);
  }
});

// ---------- 3차: 데이터에서 오는 글자(알림 종류·알림 문장)도 쉬운 말로 (docs/app/easy_terms.js) ----------
import { easyText, easyAlertTypeLabel } from '../../docs/app/easy_terms.js';

test('알림 문장: 옛 단계 이름·백지·정답 → 쉬운 말 (자료 파일은 매일 새로 만들어져 앱에서 바꿈)', () => {
  assert.equal(easyText('여러 갈래 → 선정·중간 정답'), '여러 곳에서 보임 → 선정·수상 후보');
  assert.equal(easyText('첫 신호 → 여러 갈래'), '첫 신호 → 여러 곳에서 보임');
  assert.equal(easyText('백지 신인 첫 언급 — 공연: 클럽FF'), '언급 전 신인 첫 언급 — 공연: 클럽FF');
  assert.equal(easyText('백지 → 첫 신호'), '언급 전 → 첫 신호');
  assert.equal(easyText('헬로루키 정답'), '헬로루키 수상·선정');
  assert.equal(easyText('2개 갈래에서 언급'), '신호 2종류에서 언급');
  assert.equal(easyText('PCR · 클럽'), 'PCR · 클럽');
  assert.equal(easyText(''), '');
  assert.equal(easyText(null), '');
});

test('알림 종류 이름: 앱의 쉬운 이름이 자료 파일 이름보다 먼저', () => {
  assert.equal(easyAlertTypeLabel('new_outcome', { new_outcome: '새 정답' }), '새 수상·선정');
  assert.equal(easyAlertTypeLabel('blank_first_mention', { blank_first_mention: '백지 신인 첫 언급' }), '언급 전 신인 첫 언급');
  assert.equal(easyAlertTypeLabel('spike', { spike: '언급 급증' }), '언급 급증');
  assert.equal(easyAlertTypeLabel('odd', {}), 'odd');
});

test('자료 파일 notes(설명 글) 묶음도 쉬운 말로 — 공연장·도시 화면 블록 설명 (2026-11-29)', async () => {
  const { easyNotes } = await import('../../docs/app/easy_terms.js');
  const out = easyNotes({ later_winners: '센 정답 첫 발표일보다 먼저 이 공연장에 선 팀', nights: '공연 날짜 수' });
  assert.equal(out.later_winners, '수상·선정 첫 발표일보다 먼저 이 공연장에 선 팀');
  assert.equal(out.nights, '공연 날짜 수');
  assert.deepEqual(easyNotes(null), {});
});

test('사건 기록 글: 정답 → 수상·선정, 글 속 출처 코드(instagram·overtone) → 출처 이름 (2026-11-29)', async () => {
  const { easyEventText } = await import('../../docs/app/easy_terms.js');
  const labels = { instagram: '인스타그램', overtone: '오버톤', visla: 'VISLA' };
  assert.equal(easyEventText('정답', labels), '수상·선정');
  assert.equal(easyEventText('instagram 첫 소개', labels), '인스타그램 첫 소개');
  assert.equal(easyEventText('overtone·visla 첫 소개', labels), '오버톤·VISLA 첫 소개');
  assert.equal(easyEventText('Club FF small', labels), 'Club FF small');   // 모르는 말은 그대로
  assert.equal(easyEventText(null, labels), '');
});

test('점수 기여 글: 맥락 매거진·발굴 매거진 → 큰 매거진·신인 소개 매체 (앞으로 검증 명단 이유 칸, 2026-12-01)', async () => {
  const { easyText } = await import('../../docs/app/easy_terms.js');
  assert.equal(easyText('수상 팀과 같은 무대 2.0 · 맥락 매거진 1.0'), '수상 팀과 같은 무대 2.0 · 큰 매거진 1.0');
  assert.equal(easyText('발굴 매거진 1.0'), '신인 소개 매체 1.0');
});

test('검수 웹 확인 글: 안쪽 파일·칸 이름 → 쉬운 말, 계정 이름(lur_band)은 그대로 (2026-12-01, 표시만)', async () => {
  const { easyWebNote } = await import('../../docs/app/easy_terms.js');
  assert.equal(easyWebNote('2024-09-26(멜론·벅스)을 config/debut_overrides.json 에 넣음'), '2024-09-26(멜론·벅스)을 데뷔 보정표에 넣음');
  assert.equal(easyWebNote('데뷔 2018년, 근거 2곳 → debut_overrides 반영'), '데뷔 2018년, 근거 2곳 → 데뷔 보정표 반영');
  assert.equal(easyWebNote('장르 hiphop → config/genre_overrides.json (힙합 그룹)'), '장르 힙합 → 장르 보정표 (힙합 그룹)');
  assert.equal(easyWebNote('계정 @lur_band 하나를 씀 → artist_aliases 에 별칭으로 반영'), '계정 @lur_band 하나를 씀 → 같은 팀 이름표에 별칭으로 반영');
  assert.equal(easyWebNote('확인 후 platform_ids not'), '확인 후 플랫폼 번호 not');
  assert.equal(easyWebNote('venue_aliases · venue_capacity · link_blocklist · record_splits'), '공연장 이름표 · 수용 인원 · 잘못 붙은 링크 목록 · 기록 나눔표');
  assert.equal(easyWebNote('config/other_table.json 고침'), '보정표 고침');
  assert.equal(easyWebNote('개인 공연과 밴드는 따로 → artist_aliases distinct 반영'), '개인 공연과 밴드는 따로 → 같은 팀 이름표에 "다른 팀"으로 반영');
  assert.equal(easyWebNote(null), '');
});
