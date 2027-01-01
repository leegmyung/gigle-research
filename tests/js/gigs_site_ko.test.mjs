// 새 공연 찾기 앱 빌드 뒤처리 — Evidence 기본 메뉴·버튼의 영어 글자를 한국어로 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { koLabelText, applyKoLabels } from '../../site/scripts/ko_labels.mjs';

const MENU = 'c(){t=wt(`Print PDF\n\t\t\t\t`)},l(i){t=vt(i,`Print PDF\n\t\t\t\t`)};t=wt(`Appearance \t\t\t\t\t`);'
  + 'e(2,r=s==="system"?"System":s==="light"?"Light":"Dark");'
  + '{variant:"ghost",size:"sm",class:"px-1","aria-label":"Menu"};let t,e="Open sidebar",r;d="Close sidebar";'
  + 'this.setAppearance(x);const{selectedAppearance:f}=y;';

test('koLabelText: 메뉴 글자만 바꾸고 코드 이름(setAppearance 등)은 그대로', () => {
  const { text, hits } = koLabelText(MENU);
  assert.match(text, /`PDF로 인쇄\s/);
  assert.match(text, /`화면 모드\s/);
  assert.match(text, /"기기 설정":s==="light"\?"밝게":"어둡게"/);
  assert.match(text, /"aria-label":"더보기 메뉴"/);
  assert.match(text, /e="메뉴 열기"/);
  assert.match(text, /d="메뉴 닫기"/);
  assert.match(text, /this\.setAppearance\(x\);const\{selectedAppearance:f\}/);
  assert.equal(hits.print, 2);
  assert.equal(hits.appearance, 1);
});

test('koLabelText: 해당 글자가 없으면 그대로', () => {
  const { text, hits } = koLabelText('const a=1;');
  assert.equal(text, 'const a=1;');
  assert.equal(Object.values(hits).reduce((a, b) => a + b, 0), 0);
});

test('applyKoLabels: js·html을 바꾸고, 꼭 있어야 할 메뉴 글자를 못 찾으면 멈춤', () => {
  const dir = mkdtempSync(join(tmpdir(), 'gigs-ko-'));
  mkdirSync(join(dir, 'app'), { recursive: true });
  writeFileSync(join(dir, 'app', 'a.js'), MENU);
  writeFileSync(join(dir, 'index.html'), '<span class="sr-only">Open sidebar</span>');
  const res = applyKoLabels(dir);
  assert.match(readFileSync(join(dir, 'app', 'a.js'), 'utf8'), /화면 모드/);
  assert.match(readFileSync(join(dir, 'index.html'), 'utf8'), />메뉴 열기</);
  assert.ok(res.files >= 2);

  const empty = mkdtempSync(join(tmpdir(), 'gigs-ko-'));
  writeFileSync(join(empty, 'x.js'), 'const a=1;');
  assert.throws(() => applyKoLabels(empty), /못 찾/);
});
