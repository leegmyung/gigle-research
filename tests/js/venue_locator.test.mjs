// 공연장 페이지 머리 — 자체 좌표 위치 그림 · 공식 계정 사진 링크 · 위키미디어 공용 사진 (views/venue_locator.js)
import test from 'node:test';
import assert from 'node:assert/strict';
import { venueLocatorHtml, officialPhotoLinkHtml, venuePhotoHtml, isUsablePhoto } from '../../docs/app/views/venue_locator.js';

// 네모 두 칸짜리 가짜 지도 — 서울(126.8~127.2, 37.4~37.7) · 경기(그 둘레)
const sq = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]];
const GEO = {
  regions: [
    { code: 'KR-11', name: '서울', full: '서울특별시', bbox: [126.8, 37.4, 127.2, 37.7], rings: [sq(126.8, 37.4, 127.2, 37.7)] },
    { code: 'KR-41', name: '경기', full: '경기도', bbox: [126.5, 37.0, 127.6, 38.2], rings: [sq(126.5, 37.0, 127.6, 38.2), sq(126.8, 37.4, 127.2, 37.7)] },
  ],
};
const HERE = { name: '롤링홀', city: '서울', lat: 37.5485, lon: 126.9201 };
const OTHERS = [
  HERE,
  { name: '클럽 FF', city: '서울', lat: 37.551, lon: 126.922 },
  { name: '벨로주', city: '서울', lat: 37.556, lon: 126.93 },
  { name: '@계정공연', city: '서울', lat: 37.55, lon: 126.92 },          // 공연장이 아님
  { name: '수원 공연장', city: '수원', lat: 37.26, lon: 127.03 },          // 다른 시·도
  { name: '닫힌 곳', city: '서울', lat: 37.54, lon: 126.95, status: 'closed' },
  { name: '좌표 없음', city: '서울' },
  { name: '노원 먼 곳', city: '서울', lat: 37.65, lon: 127.06 },           // 같은 서울이지만 2km 밖
];

test('위치 그림: 시·도 윤곽 + 이 공연장 진한 점 + 같은 동네(반경 2km) 공연장 흐린 점', () => {
  const html = venueLocatorHtml({ geo: GEO, venue: HERE, others: OTHERS });
  assert.match(html, /<svg[^>]*class="vloc-svg"/);
  assert.match(html, /class="vloc-region is-here"[^>]*data-sido="서울"/);
  assert.equal((html.match(/vloc-dot is-self/g) || []).length, 1);
  assert.equal((html.match(/vloc-dot is-near/g) || []).length, 2, '클럽 FF · 벨로주만 (자기·@계정·멀리 있는 곳·폐업·좌표 없음 제외)');
  assert.match(html, /href="#\/venue\/%ED%81%B4%EB%9F%BD%20FF"/, '흐린 점은 그 공연장 페이지로');
  assert.match(html, /흐린 점 = 2km 안 공연장 2곳 \(점선 원\)/);
  assert.match(html, /class="vloc-ring"/, '동네 범위(반경 2km) 점선 원');
  assert.match(html, /Natural Earth/, '경계 출처 표시');
  assert.doesNotMatch(html, /수원 공연장|@계정공연|닫힌 곳|노원 먼 곳/);
});

test('위치 그림: viewBox 는 이 공연장을 품는다', () => {
  const html = venueLocatorHtml({ geo: GEO, venue: HERE, others: [] });
  const [x, y, w, h] = html.match(/viewBox="([^"]+)"/)[1].split(' ').map(Number);
  const cx = Number(html.match(/vloc-dot is-self"[^>]*cx="([^"]+)"/)[1]);
  const cy = Number(html.match(/vloc-dot is-self"[^>]*cy="([^"]+)"/)[1]);
  assert.ok(cx > x && cx < x + w && cy > y && cy < y + h);
  assert.doesNotMatch(html, /흐린 점|vloc-ring/, '이웃이 없으면 흐린 점 설명·원도 없음');
});

test('위치 그림: 좌표·지도·시·도가 없으면 빈 문자열', () => {
  assert.equal(venueLocatorHtml({ geo: GEO, venue: { name: 'x', city: '서울' }, others: OTHERS }), '');
  assert.equal(venueLocatorHtml({ geo: null, venue: HERE, others: OTHERS }), '');
  assert.equal(venueLocatorHtml({ geo: GEO, venue: { name: '바다', lat: 33, lon: 120 }, others: [] }), '');
});

test('위치 그림: 이름은 이스케이프', () => {
  const html = venueLocatorHtml({ geo: GEO, venue: { ...HERE, name: '<b>홀</b>' }, others: [] });
  assert.doesNotMatch(html, /<b>홀/);
});

test('공식 계정 사진 링크: 인스타 먼저, 없으면 공식 누리집, 그 밖 출처는 링크 안 함', () => {
  const ig = officialPhotoLinkHtml([
    { url: 'https://www.indiego.co.kr/venues/35', note: '인디고 공연장 페이지' },
    { url: 'https://www.instagram.com/rollinghall/', note: '공연장 공식 인스타그램' },
  ]);
  assert.match(ig, /href="https:\/\/www\.instagram\.com\/rollinghall\/"/);
  assert.match(ig, /공식 계정에서 사진 보기 ↗/);
  assert.match(ig, /rel="noopener noreferrer"/);
  const home = officialPhotoLinkHtml([{ url: 'https://example-hall.kr/', note: '공연장 공식 누리집' }]);
  assert.match(home, /href="https:\/\/example-hall\.kr\/"/);
  for (const s of [
    { url: 'https://indistreet.com/events/1', note: '우리 공연 데이터 원본 공연 페이지' },
    { url: 'https://www.kopis.or.kr/por/db/prfplc/x', note: 'KOPIS 공연시설 정보 — 공식' },
    { url: 'https://namu.wiki/w/x', note: '나무위키' },
    { url: 'https://m.search.naver.com/x', note: '네이버 검색 결과' },
    { url: 'javascript:alert(1)', note: '공식 인스타그램' },
  ]) assert.equal(officialPhotoLinkHtml([s]), '', s.url);
  assert.equal(officialPhotoLinkHtml(null), '');
});

const PHOTO = {
  file: 'File:Rolling Hall.jpg',
  thumb: 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Rolling_Hall.jpg/640px-Rolling_Hall.jpg',
  artist: 'Kim <Photo>',
  license: 'CC BY-SA 4.0',
  url: 'https://commons.wikimedia.org/wiki/File:Rolling_Hall.jpg',
  checked: '2026-11-29',
};

test('공용 사진: 사진 + "사진: 저작자 · 라이선스 · 위키미디어 공용" 원본 링크', () => {
  const html = venuePhotoHtml(PHOTO, '롤링홀');
  assert.match(html, /<img[^>]*src="https:\/\/upload\.wikimedia\.org\/[^"]+"/);
  assert.match(html, /alt="롤링홀 사진"/);
  assert.match(html, /loading="lazy"/);
  assert.match(html, /사진: Kim &lt;Photo&gt; · CC BY-SA 4\.0 · <a[^>]*href="https:\/\/commons\.wikimedia\.org\/wiki\/File:Rolling_Hall\.jpg"[^>]*>위키미디어 공용<\/a>/);
});

test('공용 사진: 저작자·라이선스·원본 링크가 빠졌거나 공용 주소가 아니면 안 보임', () => {
  assert.equal(isUsablePhoto(PHOTO), true);
  for (const k of ['thumb', 'artist', 'license', 'url']) assert.equal(venuePhotoHtml({ ...PHOTO, [k]: '' }, '롤링홀'), '', k);
  assert.equal(venuePhotoHtml({ ...PHOTO, thumb: 'https://example.com/a.jpg' }, '롤링홀'), '');
  assert.equal(venuePhotoHtml({ ...PHOTO, url: 'https://example.com/File:a' }, '롤링홀'), '');
  assert.equal(venuePhotoHtml({ ...PHOTO, license: 'Fair use' }, '롤링홀'), '', '자유 라이선스만');
  assert.equal(venuePhotoHtml(null, '롤링홀'), '');
});

test('공용 사진: 새 썸네일 주소(thumb.wikimedia.org) 허용 · 라이선스 주소가 있으면 라이선스 이름을 링크로', () => {
  const html = venuePhotoHtml({ ...PHOTO, thumb: 'https://thumb.wikimedia.org/wikipedia/commons/thumb/6/6d/A.jpg/960px-A.jpg', license_url: 'https://creativecommons.org/licenses/by/4.0' }, '클럽');
  assert.match(html, /src="https:\/\/thumb\.wikimedia\.org\//);
  assert.match(html, /<a[^>]*href="https:\/\/creativecommons\.org\/licenses\/by\/4\.0"[^>]*>CC BY-SA 4\.0<\/a>/);
  assert.doesNotMatch(venuePhotoHtml({ ...PHOTO, license_url: 'javascript:x' }, '클럽'), /javascript:/);
});
