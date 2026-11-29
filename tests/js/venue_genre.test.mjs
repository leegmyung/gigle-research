// 공연장 대표 장르 꼬리표·필터 (2026-11-29 '공연장마다 장르도 설정'): venue_profiles.genres·genre_basis. node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { matchesVenueGenre, UNKNOWN_GENRE, venueGenreOptions, venueGenreTags } from '../../docs/app/components/venue_genre.js';

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
const LIST = [
  { name: 'A', genres: ['록·밴드'] },
  { name: 'B', genres: ['록·밴드', '포크·싱어송라이터'] },
  { name: 'C', genres: ['재즈'], genre_basis: "이름에 '재즈' 표시" },
  { name: 'D', genres: [] },
  { name: 'E' },
];

test('필터 선택지: 많은 순 → 이름 순, 장르 모름은 맨 뒤', () => {
  const opts = venueGenreOptions(LIST);
  assert.deepEqual(opts.map(o => [o.value, o.n]), [['록·밴드', 2], ['재즈', 1], ['포크·싱어송라이터', 1], [UNKNOWN_GENRE, 2]]);
  assert.equal(opts.at(-1).label, '장르 모름');
});

test('필터: 두 번째 장르로도 걸리고, 모름은 빈 곳만', () => {
  assert.deepEqual(LIST.filter(v => matchesVenueGenre(v, '포크·싱어송라이터')).map(v => v.name), ['B']);
  assert.deepEqual(LIST.filter(v => matchesVenueGenre(v, UNKNOWN_GENRE)).map(v => v.name), ['D', 'E']);
  assert.equal(LIST.filter(v => matchesVenueGenre(v, '')).length, 5);
});

test('꼬리표: 장르마다 하나, 근거는 title, 빈 곳은 아무것도 안 그림', () => {
  const html = venueGenreTags(LIST[2], esc);
  assert.match(html, /class="venue-genre-tag"/);
  assert.match(html, /title="[^"]*재즈/);
  assert.equal((venueGenreTags(LIST[1], esc).match(/venue-genre-tag/g) || []).length, 2);
  assert.equal(venueGenreTags(LIST[3], esc), '');
  assert.equal(venueGenreTags(LIST[4], esc), '');
});

test('목록·공연장 페이지가 꼬리표를 쓰고 목록에 장르 필터가 있음', () => {
  const list = readFileSync(new URL('../../docs/app/views/venues_list.js', import.meta.url), 'utf8');
  assert.match(list, /data-vl-genre/);
  assert.match(list, /venueGenreTags\(/);
  const page = readFileSync(new URL('../../docs/app/views/venue.js', import.meta.url), 'utf8');
  assert.match(page, /venueGenreTags\(/);
});
