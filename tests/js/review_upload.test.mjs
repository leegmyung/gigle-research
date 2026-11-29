// 검수 결과 웹에서 바로 올리기 (docs/app/review_upload.js) — 미리 채운 GitHub 이슈 주소·나눠 올리기·'올림' 표시 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  REVIEW_ISSUE_BASE, MAX_URL, PRIVACY_NOTE, issueTitle, planUploads, readUploaded, markUploaded, pendingEntries, clearUploaded, verdictSig,
} from '../../docs/app/review_upload.js';
import { verdictEntries, verdictsCsv } from '../../docs/app/review_data.js';

function memStorage() {
  const m = new Map();
  return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k) };
}

const ROWS = Array.from({ length: 3 }, (_, i) => ({
  team_key: `t${i}`, display_name: `팀${i}`, reason: 'genre', reason_label: '장르 추정·빈칸', detail: '대표 장르 빈칸', key_hash: 'abcd1234',
}));
const VERDICTS = { 't0|genre': { verdict: 'right', memo: '', at: '2026-11-29' }, 't1|genre': { verdict: 'wrong', memo: '재즈, 확실', at: '2026-11-29' } };

function decode(url) {
  const q = new URL(url).searchParams;
  return { title: q.get('title'), body: q.get('body'), labels: q.get('labels') };
}

test('검수 결과 줄 묶음: 판정·메모가 있는 줄만, 결과 복사 CSV 와 같은 칸', () => {
  const entries = verdictEntries(ROWS, VERDICTS);
  assert.deepEqual(entries.map(e => e.key), ['t0|genre', 't1|genre']);
  assert.equal(entries[1].sig, verdictSig(VERDICTS['t1|genre']));
  const csv = verdictsCsv(ROWS, VERDICTS).trim().split('\n');
  assert.equal(csv.length, 3);
  assert.match(csv[2], /"재즈, 확실"/);
});

test('이슈 주소: GitHub 새 이슈, 라벨 review, 제목에 날짜·줄 수, 본문에 CSV 울타리', () => {
  const plan = planUploads(verdictEntries(ROWS, VERDICTS), { day: '2026-11-29' });
  assert.equal(plan.length, 1);
  assert.ok(plan[0].url.startsWith(`${REVIEW_ISSUE_BASE}?`));
  const { title, body, labels } = decode(plan[0].url);
  assert.equal(labels, 'review');
  assert.equal(title, '검수 결과 2026-11-29 2줄');
  assert.match(body, /```csv\nteam_key,display_name,reason/);
  assert.match(body, /t1,팀1,genre,장르 추정·빈칸,wrong,틀림,"재즈, 확실"/);
  assert.match(body, /\n```\n/);
  assert.deepEqual(plan[0].keys.map(k => k.key), ['t0|genre', 't1|genre']);
});

test('주소가 길면 여러 이슈로 나눠 순서를 붙인다 (1/N …), 줄은 빠지지 않는다', () => {
  const rows = Array.from({ length: 120 }, (_, i) => ({ team_key: `team${i}`, display_name: `팀${i}`, reason: 'newcomer_unverified',
    reason_label: '신인 미확인', detail: '멜론·스포티파이 프로필 없음 — 신인인지 확인 못 함 · 벅스 발매 기록 첫 발매 2022-10-20 (발매 7건)', key_hash: 'abcd1234' }));
  const verdicts = Object.fromEntries(rows.map(r => [`${r.team_key}|${r.reason}`, { verdict: 'right', memo: '메모 조금', at: '2026-11-29' }]));
  const plan = planUploads(verdictEntries(rows, verdicts), { day: '2026-11-29' });
  assert.ok(plan.length >= 2);
  assert.ok(plan.every(p => p.url.length <= MAX_URL));
  assert.equal(plan.reduce((n, p) => n + p.keys.length, 0), 120);
  assert.equal(decode(plan[0].url).title, `검수 결과 2026-11-29 ${plan[0].keys.length}줄 (1/${plan.length})`);
  assert.equal(decode(plan[1].url).title.endsWith(`(2/${plan.length})`), true);
  for (const p of plan) assert.match(decode(p.url).body, /^[\s\S]*```csv\nteam_key,/);   // 나눈 이슈마다 머리글
});

test('한 줄만으로도 너무 길면 근거 문장(detail)을 비워서라도 올린다', () => {
  const rows = [{ ...ROWS[0], detail: '가'.repeat(5000) }];
  const plan = planUploads(verdictEntries(rows, { 't0|genre': { verdict: 'right', memo: '', at: '2026-11-29' } }), { day: '2026-11-29' });
  assert.equal(plan.length, 1);
  assert.ok(plan[0].url.length <= MAX_URL);
  assert.doesNotMatch(decode(plan[0].url).body, /가가가/);
});

test("'올림' 표시: 올린 줄은 다시 안 올리고, 판정·메모를 바꾸면 다시 올릴 줄이 된다", () => {
  const st = memStorage();
  const entries = verdictEntries(ROWS, VERDICTS);
  assert.equal(pendingEntries(entries, readUploaded(st)).length, 2);
  markUploaded(entries.slice(0, 1), st);
  assert.deepEqual(pendingEntries(entries, readUploaded(st)).map(e => e.key), ['t1|genre']);
  const changed = verdictEntries(ROWS, { ...VERDICTS, 't0|genre': { verdict: 'wrong', memo: '', at: '2026-11-29' } });
  assert.equal(pendingEntries(changed, readUploaded(st)).length, 2);
  clearUploaded(st);
  assert.deepEqual(readUploaded(st), {});
});

test('저장소가 막혀도(사생활 보호 창) 터지지 않는다', () => {
  const broken = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }, removeItem() { throw new Error('blocked'); } };
  assert.deepEqual(readUploaded(broken), {});
  assert.doesNotThrow(() => markUploaded([{ key: 'a|genre', sig: 'right||' }], broken));
  assert.doesNotThrow(() => clearUploaded(broken));
});

test('안내 문구와 제목', () => {
  assert.equal(PRIVACY_NOTE, '공개 저장소 이슈로 올라가요 — 메모에 개인정보는 적지 마세요');
  assert.equal(issueTitle('2026-11-29', 5, 1, 1), '검수 결과 2026-11-29 5줄');
  assert.equal(issueTitle('2026-11-29', 5, 2, 3), '검수 결과 2026-11-29 5줄 (2/3)');
});
