// 발굴 표 팀 칸 (docs/app/cand_row.js) — 팀 이름 자체가 링크, 옆 사진·▸·▶ 단추 없음 (2026-11-29 발굴 정리) (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { candTeamCellHtml } from '../../docs/app/cand_row.js';

const R = { team_key: '칩포스트갱', display_name: '칩 포스트 갱' };

test('팀 이름 = 팀 페이지 링크, 사진·단추 없음', () => {
  const html = candTeamCellHtml(R, { idx: 0, subRowHtml: '<div class="row-team-sub">여러 곳</div>' });
  assert.match(html, /<a class="row-team-link" href="#\/team\/%EC%B9%A9%ED%8F%AC%EC%8A%A4%ED%8A%B8%EA%B0%B1">칩 포스트 갱<\/a>/);
  assert.doesNotMatch(html, /<button/);
  assert.doesNotMatch(html, /class="[^"]*avatar/);
  assert.match(html, /row-team-sub/);
  assert.match(html, /#1/);   // 휴대폰 순위
});

test("휴대폰 칩: '최근 활동 ▲76%'처럼 무슨 숫자인지 붙여 보여 줌", () => {
  const html = candTeamCellHtml(R, { idx: 2, whyTxt: '공연장 7곳', actHtml: '<span class="act">▲ 76%</span>', rankDeltaHtml: '<span class="rank-delta">▲197</span>', nextGigText: '11/29(일) 축제' });
  assert.match(html, /최근 활동 <span class="act">▲ 76%<\/span>/);
  assert.match(html, /순위 <span class="rank-delta">▲197<\/span>/);
  assert.match(html, /11\/29\(일\) 축제/);
});

test("발굴 표엔 사진이 없으니 '아티스트 사진 출처' 문구도 없음 — 사진이 보이는 갓 데뷔 보기에만 (2026-11-29 2차)", async () => {
  const { readFileSync } = await import('node:fs');
  const js = readFileSync(new URL('../../docs/app/views/candidates.js', import.meta.url), 'utf8');
  assert.doesNotMatch(js, /candPhotoCredit/);
  assert.match(js, /id="debutPhotoCredit" hidden/);
  assert.match(js, /#debutPhotoCredit'\)\.hidden = !hasAnyImg/);
});

test("공연장 탭도 사진이 실제로 보일 때만 '아티스트 사진 출처' 문구 (2026-11-29 2차)", async () => {
  const { readFileSync } = await import('node:fs');
  const js = readFileSync(new URL('../../docs/app/views/venues.js', import.meta.url), 'utf8');
  assert.match(js, /id="venuePhotoCredit" hidden/);
  assert.match(js, /#venuePhotoCredit'\)\.hidden = !root\.querySelector\('img\.avatar'\)/);
});
