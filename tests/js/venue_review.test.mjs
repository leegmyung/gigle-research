// 검수 큐 '공연장 짝 확인'(이유 venue) 줄은 팀이 아니라 공연장으로 연결 (2026-11-29). node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { subjectHref, verdictHelp } from '../../docs/app/review_data.js';

test('venue 줄 → 우리 공연장 페이지, 팀 줄 → 팀 페이지', () => {
  assert.equal(subjectHref({ team_key: 'venue:FC1', display_name: '마포 긱라이브하우스 ↔ 긱 라이브 하우스' }),
    `#/venue/${encodeURIComponent('긱 라이브 하우스')}`);
  assert.equal(subjectHref({ team_key: '해서웨이', display_name: '해서웨이' }), `#/team/${encodeURIComponent('해서웨이')}`);
  assert.equal(subjectHref({ team_key: 'venue:FC2', display_name: '이름만' }), '#/venues');
});

test('venue 판정 도움말', () => {
  assert.match(verdictHelp('venue'), /같은 공연장/);
});

test('검수 표·오늘 볼 것 모두 subjectHref 로 연결', () => {
  const view = readFileSync(new URL('../../docs/app/views/review.js', import.meta.url), 'utf8');
  const data = readFileSync(new URL('../../docs/app/review_data.js', import.meta.url), 'utf8');
  assert.match(view, /subjectHref\(r\)/);
  assert.match(data, /href="\$\{subjectHref\(r\)\}"/);
});
