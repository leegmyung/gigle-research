// 개발 중 임시 피드백 단추 (docs/app/dev_feedback.js) — 본문·제목·주소 만들기, 길이 자르기, 모아 두기 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  KINDS, MAX_URL, ISSUE_BASE, screenLabel, entityFromHash, buildTitle, buildBody, issueUrl,
  readEntries, addEntry, clearEntries, entriesText, entriesCsv, themeLabel,
} from '../../docs/app/dev_feedback.js';

function memStorage() {
  const m = new Map();
  return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k) };
}

const ENTRY = {
  kind: '데이터 틀림',
  text: '공연 수가 이상해요\n지난달 공연이 두 번 잡혀 있음',
  hash: `#/team/${encodeURIComponent('포져군단')}/overview`,
  asOf: '2026-11-27',
  width: 1280,
  theme: 'dark',
  entity: '팀 포져군단',
  at: '2026-11-29 10:20',
};

test('종류 칩 4개', () => {
  assert.deepEqual(KINDS, ['디자인', '데이터 틀림', '기능', '기타']);
});

test('화면 이름: 주소 첫 칸으로', () => {
  assert.equal(screenLabel('#/home'), '홈');
  assert.equal(screenLabel(''), '홈');
  assert.equal(screenLabel('#/team/pcr/gigs'), '팀');
  assert.equal(screenLabel('#/venue/Club%20FF/flow'), '공연장');
  assert.equal(screenLabel('#/verify/backtest'), '검증');
  assert.equal(screenLabel('#/compare?teams=a,b'), '비교');
  assert.equal(screenLabel('#/review'), '검수');
  assert.equal(screenLabel('#/somethingnew'), 'somethingnew', '모르는 주소는 그대로');
});

test('보고 있는 팀·공연장: 주소에서 (이름은 풀어서)', () => {
  assert.deepEqual(entityFromHash('#/team/%ED%8F%AC%EC%A0%B8%EA%B5%B0%EB%8B%A8/overview'), { kind: '팀', key: '포져군단' });
  assert.deepEqual(entityFromHash('#/venue/Club%20FF/flow'), { kind: '공연장', key: 'Club FF' });
  assert.deepEqual(entityFromHash('#/festival/%EB%B6%80%EC%82%B0'), { kind: '페스티벌', key: '부산' });
  assert.equal(entityFromHash('#/discover'), null);
  assert.equal(entityFromHash('#/team/'), null);
  assert.deepEqual(entityFromHash('#/team/%E0%A4'), { kind: '팀', key: '%E0%A4' }, '깨진 인코딩은 그대로');
});

test('테마 이름', () => {
  assert.equal(themeLabel('dark'), '블랙');
  assert.equal(themeLabel('light'), '화이트');
});

test('제목: [피드백] 화면이름 — 첫 줄 (길면 자름)', () => {
  assert.equal(buildTitle(ENTRY), '[피드백] 팀 — 공연 수가 이상해요');
  assert.equal(buildTitle({ ...ENTRY, text: '   ' }), '[피드백] 팀 — 데이터 틀림', '글이 비면 종류');
  const long = buildTitle({ ...ENTRY, text: '가'.repeat(200) });
  assert.ok(long.length <= 80, `제목 ${long.length}자`);
  assert.ok(long.endsWith('…'));
});

test('본문: 글 + 자동으로 담은 정보', () => {
  const b = buildBody(ENTRY);
  assert.ok(b.startsWith('공연 수가 이상해요\n지난달 공연이 두 번 잡혀 있음'));
  for (const s of ['종류: 데이터 틀림', `화면: ${ENTRY.hash}`, '기준일: 2026-11-27', '화면 폭: 1280px', '테마: 블랙', '보고 있던 것: 팀 포져군단', '남긴 때: 2026-11-29 10:20']) {
    assert.ok(b.includes(s), s);
  }
  assert.ok(!buildBody({ ...ENTRY, entity: '' }).includes('보고 있던 것'), '없으면 줄도 없음');
});

test('GitHub 새 이슈 주소: 라벨 feedback, 제목·본문 미리 채움', () => {
  const u = new URL(issueUrl(ENTRY));
  assert.equal(`${u.origin}${u.pathname}`, ISSUE_BASE);
  assert.equal(u.searchParams.get('labels'), 'feedback');
  assert.equal(u.searchParams.get('title'), buildTitle(ENTRY));
  assert.equal(u.searchParams.get('body'), buildBody(ENTRY));
});

test('주소가 길이 제한을 넘으면 글을 잘라 맞춤 (정보 줄은 남김)', () => {
  const big = { ...ENTRY, text: '긴 피드백 '.repeat(3000) };
  const url = issueUrl(big);
  assert.ok(url.length <= MAX_URL, `주소 ${url.length}자`);
  const body = new URL(url).searchParams.get('body');
  assert.ok(body.includes('길어서 잘림'));
  assert.ok(body.includes('기준일: 2026-11-27'), '정보 줄은 남음');
  assert.ok(issueUrl(big, { maxLen: 3000 }).length <= 3000);
  assert.ok(!new URL(issueUrl(ENTRY)).searchParams.get('body').includes('길어서 잘림'), '짧으면 안 자름');
});

test('브라우저에 모아 두기: 더하기·읽기·비우기 (원래 목록은 그대로)', () => {
  const st = memStorage();
  assert.deepEqual(readEntries(st), []);
  const one = addEntry(st, { ...ENTRY, via: 'github' });
  const two = addEntry(st, { ...ENTRY, kind: '디자인', via: 'saved' });
  assert.equal(one.length, 1);
  assert.equal(two.length, 2);
  assert.equal(readEntries(st).length, 2);
  clearEntries(st);
  assert.deepEqual(readEntries(st), []);
});

test('저장소가 깨졌거나 막혀도 죽지 않음', () => {
  const bad = { getItem: () => '{not json', setItem: () => { throw new Error('quota'); }, removeItem: () => {} };
  assert.deepEqual(readEntries(bad), []);
  assert.deepEqual(readEntries(null), []);
  assert.equal(addEntry(bad, ENTRY).length, 1, '저장은 실패해도 목록은 돌려줌');
});

test('모아 둔 피드백 복사 글: 하나씩 제목·본문', () => {
  const t = entriesText([ENTRY, { ...ENTRY, kind: '기능', text: '버튼이 안 눌려요' }]);
  assert.ok(t.includes('[피드백] 팀 — 공연 수가 이상해요'));
  assert.ok(t.includes('[피드백] 팀 — 버튼이 안 눌려요'));
  assert.ok(t.includes('기준일: 2026-11-27'));
  assert.equal(entriesText([]), '');
});

test('CSV: 머리줄 + 쉼표·따옴표·줄바꿈 감싸기', () => {
  const csv = entriesCsv([{ ...ENTRY, text: '쉼표, "따옴표"\n줄바꿈', via: 'saved' }]);
  const lines = csv.split('\r\n');
  assert.equal(lines[0], '남긴 때,종류,화면,기준일,화면 폭,테마,보고 있던 것,내용,보낸 길');
  assert.ok(csv.includes('"쉼표, ""따옴표""\n줄바꿈"'));
  assert.ok(csv.includes(',블랙,'));
  assert.ok(csv.includes(',브라우저에 저장'));
});

// 피드백 들어가는 길 두 곳을 이름으로 구분 (2026-11-29): 오른쪽 아래 임시 단추 = '개발 중 의견', 팀·공연장 화면 아래 = '데이터 오류 신고'
test("두 길 이름: 임시 단추 '개발 중 의견' · 화면 아래 신고 '데이터 오류 신고 ↗', 창 안에 다른 길 안내", async () => {
  const { DEV_FEEDBACK_LABEL, PANEL_HTML } = await import('../../docs/app/dev_feedback.js');
  const { DATA_REPORT_LABEL, DATA_REPORT_TITLE } = await import('../../docs/app/ui.js');
  assert.equal(DEV_FEEDBACK_LABEL, '개발 중 의견');
  assert.equal(DATA_REPORT_LABEL, '데이터 오류 신고 ↗');
  assert.match(DATA_REPORT_TITLE, /공개/);
  assert.match(DATA_REPORT_TITLE, /연락처/);
  assert.match(PANEL_HTML, /<strong id="devFbTitle">개발 중 의견<\/strong>/);
  assert.match(PANEL_HTML, /데이터 오류 신고/);   // 팀·공연장 정보가 틀리면 그쪽으로
});

// 넓은 화면에서는 오른쪽 아래에 떠서 표 오른쪽 끝 단추(담기·▶)를 가리던 것 → 위쪽 띠 '내보내기' 옆에 붙임 (2026-11-29)
test('단추 자리: 961px 이상은 위쪽 띠, 좁은 화면은 오른쪽 아래 그대로', async () => {
  const { dockPlace, DOCK_MIN_WIDTH } = await import('../../docs/app/dev_feedback.js');
  assert.equal(DOCK_MIN_WIDTH, 961);
  assert.equal(dockPlace(1280), 'top');
  assert.equal(dockPlace(961), 'top');
  assert.equal(dockPlace(960), 'float');
  assert.equal(dockPlace(375), 'float');
  assert.equal(dockPlace(undefined), 'float');
});
