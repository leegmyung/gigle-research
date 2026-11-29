// 검수 화면 '오늘 먼저 볼 20개' — 근거 링크·한 줄 요약·판정 뜻·남은 시간 (docs/app/review_data.js) (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  rowLinks, linksHtml, verdictHelp, todayEta, todayRowHtml, parseReviewCsv, machineBadgeHtml, withSampleRows,
  saveVerdict, readVerdicts, freshVerdicts, verdictsCsv, resetReviewMemory, webCheckHtml,
} from '../../docs/app/review_data.js';

const ROW = {
  priority: '1', reason: 'established', reason_label: '기성 의심', team_key: '아토', display_name: '아토', rank: '10', is_outcome: '0',
  detail: '가장 이른 기록 2018-07-31 — 우리 신호(공연 indistreet) 2018-07-31 · 5년보다 이름, 독립 출처 1곳',
  evidence_url: 'https://www.melon.com/artist/detail.htm?artistId=1',
  summary: '첫 포착 2018-07-31 · 첫 발매 2024-02-21 · 공연 33',
  links: JSON.stringify([['멜론', 'https://www.melon.com/artist/detail.htm?artistId=1'], ['인스타그램', 'https://www.instagram.com/ato/']]),
  today_order: '1', today_group: '상위 50 팀',
};

test('근거 링크: links 칸(JSON)을 읽고, 없으면 evidence_url 하나, 이상한 주소는 버린다', () => {
  assert.deepEqual(rowLinks(ROW).map(l => l.label), ['멜론', '인스타그램']);
  assert.deepEqual(rowLinks({ evidence_url: 'https://x.test/a' }), [{ label: '열기', url: 'https://x.test/a' }]);
  assert.deepEqual(rowLinks({ links: '깨진 글자', evidence_url: '' }), []);
  assert.deepEqual(rowLinks({ links: JSON.stringify([['나쁜', 'javascript:alert(1)'], ['좋은', 'https://ok.test/']]) }).map(l => l.label), ['좋은']);
});

test('근거 링크 HTML: 새 창으로 열리고, 없으면 —', () => {
  const html = linksHtml(ROW);
  assert.equal((html.match(/target="_blank" rel="noopener noreferrer"/g) || []).length, 2);
  assert.match(html, /멜론 ↗/);
  assert.match(linksHtml({}), /—/);
});

test('판정 뜻: 이유마다 "맞음"이 무엇인지 알려 준다 (표본은 달이 붙어도 같은 뜻)', () => {
  assert.match(verdictHelp('established'), /맞음 = .*기성/);
  assert.match(verdictHelp('duplicate'), /맞음 = .*같은 팀/);
  assert.match(verdictHelp('link_mid'), /틀림 = /);
  assert.match(verdictHelp('sample_debut@2026-11'), /맞음 = .*적힌 값/);
  assert.equal(verdictHelp('모르는이유'), '');
});

test('남은 시간: 한 줄에 30초, 20줄이면 약 10분 · 다 보면 끝', () => {
  const rows = Array.from({ length: 20 }, (_, i) => ({ team_key: `t${i}`, reason: 'genre' }));
  assert.deepEqual(todayEta(rows, {}), { total: 20, done: 0, text: '약 10분' });
  const verdicts = Object.fromEntries(rows.slice(0, 19).map(r => [`${r.team_key}|genre`, { verdict: 'right' }]));
  assert.deepEqual(todayEta(rows, verdicts), { total: 20, done: 19, text: '약 1분' });
  verdicts['t19|genre'] = { verdict: 'unsure' };
  assert.equal(todayEta(rows, verdicts).text, '모두 확인했어요');
});

test('오늘 볼 줄: 번호·묶음·전체 근거 문장·요약·판정 뜻·링크·단추가 펼쳐져 있다', () => {
  const html = todayRowHtml(ROW, { verdict: 'right', memo: '2018 데뷔' });
  assert.match(html, /data-rv-row="아토\|established"/);
  assert.match(html, /class="[^"]*is-done/);
  assert.match(html, />1</);
  assert.match(html, /상위 50 팀/);
  assert.match(html, /후보 10위/);
  assert.match(html, /독립 출처 1곳/);
  assert.ok(!html.includes('why-clamp'));                       // 접지 않는다
  assert.match(html, /첫 포착 2018-07-31/);
  assert.match(html, /맞음 = /);
  assert.match(html, /인스타그램 ↗/);
  assert.equal((html.match(/data-rv-verdict="/g) || []).length, 3);
  assert.match(html, /data-rv-verdict="right" aria-pressed="true"/);
  assert.match(html, /value="2018 데뷔"/);
});

test('오늘 볼 줄: 글자는 그대로 태그가 되지 않는다', () => {
  const html = todayRowHtml({ ...ROW, display_name: '<img src=x>', detail: '<b>', summary: '<i>' }, undefined);
  assert.ok(!html.includes('<img src=x>'));
  assert.ok(!html.includes('<b>'));
  assert.ok(!html.includes('<i>'));
});

test('오늘 볼 파일도 같은 CSV 읽기를 쓴다 (따옴표 안 JSON)', () => {
  const csv = 'reason,team_key,links,today_order\ngenre,a,"[[""멜론"", ""https://m.test/a""]]",1\n';
  assert.deepEqual(rowLinks(parseReviewCsv(csv)[0]), [{ label: '멜론', url: 'https://m.test/a' }]);
});

test('기계가 먼저 본 답: 일치·불일치 꼬리표와 근거, 판단이 없으면 옅은 한 줄', () => {
  const agree = machineBadgeHtml({ machine: 'agree', machine_note: 'iTunes 2021 · 벅스 2021' });
  assert.match(agree, /class="rv-machine is-agree"/);
  assert.match(agree, /다른 출처와 일치/);
  assert.match(agree, /iTunes 2021/);
  const bad = machineBadgeHtml({ machine: 'disagree', machine_note: '포크라노스 <록>' });
  assert.match(bad, /class="rv-machine is-disagree"/);
  assert.match(bad, /다른 출처와 불일치/);
  assert.ok(!bad.includes('<록>'));
  assert.match(machineBadgeHtml({ machine: '', machine_note: '견줄 다른 출처 없음' }), /기계 판단 없음 — 견줄 다른 출처 없음/);
  assert.equal(machineBadgeHtml({ reason: 'genre' }), '');                  // 표본 줄이 아니면 아무것도
});

test('오늘 볼 줄에도 기계의 답이 붙는다', () => {
  assert.match(todayRowHtml({ ...ROW, reason: 'sample_debut@2026-11', machine: 'agree', machine_note: 'iTunes 2021' }, undefined), /다른 출처와 일치/);
});

test('표본 줄 순서: 불일치 → 판단 없음 → 일치 (사람은 위에서부터 보면 된다), 묶음 안 원래 순서는 유지', () => {
  const s = (team, machine) => ({ reason: 'sample_debut@2026-11', reason_label: '표본 · 데뷔일', team_key: team, machine });
  const rows = withSampleRows([{ reason: 'genre', team_key: 'q' }], [s('a', 'agree'), s('b', ''), s('c', 'disagree'), s('d', ''), s('e', 'agree')]);
  assert.deepEqual(rows.map(r => r.team_key), ['q', 'c', 'b', 'd', 'a', 'e']);
});

function memStore() {
  const m = new Map();
  return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)) };
}

test('판정에 핵심 값 지문(key_hash)을 같이 저장하고, 내보내기에도 싣는다 (합친 줄의 sub_keys 포함)', () => {
  resetReviewMemory();
  const st = memStore();
  const r = { team_key: 'a', display_name: 'A', reason: 'newcomer_unverified', reason_label: '신인 미확인', detail: '문장', key_hash: 'kn',
    sub_keys: '[{"reason": "genre", "key_hash": "kg"}]' };
  saveVerdict(r, { verdict: 'right', memo: '' }, st);
  assert.equal(readVerdicts(st)['a|newcomer_unverified'].kh, 'kn');
  const csv = verdictsCsv([r], readVerdicts(st));
  const out = parseReviewCsv(csv)[0];
  assert.equal(out.key_hash, 'kn');
  assert.equal(JSON.parse(out.sub_keys)[0].key_hash, 'kg');
  assert.equal(out.verdict, 'right');
  assert.deepEqual(csv.split('\n')[0].split(',').slice(0, 9),
    ['team_key', 'display_name', 'reason', 'reason_label', 'verdict', 'verdict_label', 'memo', 'detail', 'checked_at']);   // 옛 칸 순서 그대로
});

test('핵심 값이 바뀐 줄의 옛 판정은 다시 보게 한다 (문장만 바뀐 것은 그대로, 지문 없는 옛 판정도 그대로)', () => {
  const rows = [{ team_key: 'a', reason: 'genre', key_hash: 'new' }, { team_key: 'b', reason: 'genre', key_hash: 'same' },
    { team_key: 'c', reason: 'genre', key_hash: 'k' }, { team_key: 'd', reason: 'genre' }];
  const verdicts = { 'a|genre': { verdict: 'right', kh: 'old' }, 'b|genre': { verdict: 'right', kh: 'same' },
    'c|genre': { verdict: 'wrong' }, 'd|genre': { verdict: 'right', kh: 'x' }, 'gone|genre': { verdict: 'right', kh: 'y' } };
  const fresh = freshVerdicts(rows, verdicts);
  assert.deepEqual(Object.keys(fresh).sort(), ['b|genre', 'c|genre', 'd|genre', 'gone|genre']);
  assert.ok(verdicts['a|genre']);                                  // 원본은 그대로
});

test('웹 확인 기록: 검색해 본 날짜·결과 한 줄·열어 본 링크를 보여 주고, 기록이 없으면 빈칸', () => {
  const row = { web_checked: '2026-11-29', web_note: '검색했지만 근거 없음 <b>', web_links: JSON.stringify(['https://a.test/x', 'javascript:alert(1)']) };
  const html = webCheckHtml(row);
  assert.match(html, /class="[^"]*rv-web/);
  assert.match(html, /웹 검색으로 먼저 확인 \(2026-11-29\)/);
  assert.match(html, /검색했지만 근거 없음 &lt;b&gt;/);
  assert.equal((html.match(/target="_blank" rel="noopener noreferrer"/g) || []).length, 1);
  assert.equal(webCheckHtml({}), '');
  assert.equal(webCheckHtml({ web_note: '날짜 없음' }), '');
  assert.match(webCheckHtml({ web_checked: '2026-11-29', web_links: '깨진 글자' }), /2026-11-29/);
});

test('오늘 볼 줄에 웹 확인 기록이 같이 보인다', () => {
  assert.match(todayRowHtml({ ...ROW, web_checked: '2026-11-29', web_note: '데뷔 기록 못 찾음', web_links: '[]' }, undefined), /데뷔 기록 못 찾음/);
});
