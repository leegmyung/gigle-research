// KOPIS 출처 표시 (이용 조건) — 공연장·도시 화면에 KOPIS 공연이 섞였을 때만 공연 목록 아래 한 줄. node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { KOPIS_CREDIT, kopisCreditHtml, showGroupSources } from '../../docs/app/components/source_credit.js';
import { SOURCE_LABELS } from '../../docs/app/ui.js';

test('출처 문구는 이용 조건 그대로', () => {
  assert.equal(KOPIS_CREDIT, '출처: (재)예술경영지원센터 공연예술통합전산망(www.kopis.or.kr)');
});

test('KOPIS 가 없으면 아무것도 안 그림', () => {
  assert.equal(kopisCreditHtml(['indistreet', 'indiego']), '');
  assert.equal(kopisCreditHtml([]), '');
  assert.equal(kopisCreditHtml(undefined), '');
});

test('KOPIS 가 있으면 작은 회색 줄 하나', () => {
  const html = kopisCreditHtml(new Set(['indistreet', 'kopis']));
  assert.ok(html.includes(KOPIS_CREDIT), html);
  assert.ok(html.includes('class="small muted source-credit"'), html);
  assert.equal((html.match(/<p/g) || []).length, 1);
});

test('공연장 공연 묶음 → 출처 코드', () => {
  const groups = [{ teams: [{ source: 'indistreet' }, { source: 'kopis' }] }, { teams: [{ source: '' }] }, { teams: [] }];
  assert.deepEqual([...showGroupSources(groups)].sort(), ['indistreet', 'kopis']);
  assert.deepEqual([...showGroupSources(undefined)], []);
});

test('출처 칸 이름표: kopis → KOPIS', () => {
  assert.equal(SOURCE_LABELS.kopis, 'KOPIS');
});

test('공연장·도시 화면이 출처 줄을 그림 (공연 목록·공연 수 근거 아래)', async () => {
  const { readFileSync } = await import('node:fs');
  for (const f of ['venue_tables.js', 'city.js', 'city_page.js']) {
    const src = readFileSync(new URL(`../../docs/app/views/${f}`, import.meta.url), 'utf8');
    assert.ok(src.includes("from '../components/source_credit.js'"), `${f}: source_credit 를 안 씀`);
    assert.ok(src.includes('kopisCreditHtml('), `${f}: 출처 줄을 안 그림`);
  }
});

test('도시 화면은 자료의 credits 에 kopis 가 있을 때만', async () => {
  const { readFileSync } = await import('node:fs');
  for (const f of ['city.js', 'city_page.js']) {
    const src = readFileSync(new URL(`../../docs/app/views/${f}`, import.meta.url), 'utf8');
    assert.match(src, /kopisCreditHtml\([^)]*credits/, f);
  }
});
