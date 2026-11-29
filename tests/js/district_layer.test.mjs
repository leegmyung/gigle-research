// 시·군·구 층(components/district_layer.js) 순수 함수 — 좌표→구, 구별 합계, 면·라벨 HTML, 확대 범위 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  districtOfPoint, assignDistricts, aggregateByDistrict, districtPathsSvg, districtLabelsHtml, districtZoomBbox,
  sigunguUrl, districtTipHtml,
} from '../../docs/app/components/district_layer.js';

const square = (x, y, s) => [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]];
const sg = {
  code: 'KR-11', name: '서울', full: '서울특별시',
  districts: [
    { code: '11440', name: '마포', full: '마포구', bbox: [126.9, 37.5, 127.0, 37.6], at: [126.95, 37.55], rings: [square(126.9, 37.5, 0.1)] },
    { code: '11110', name: '종로', full: '종로구', bbox: [127.0, 37.5, 127.1, 37.6], at: [127.05, 37.55], rings: [square(127.0, 37.5, 0.1)] },
    { code: '11140', name: '중구', full: '중구', bbox: [127.1, 37.5, 127.2, 37.6], at: [127.15, 37.55], rings: [square(127.1, 37.5, 0.1)] },
  ],
};
const venues = [
  { name: 'A', lat: 37.55, lon: 126.95, nights12: 100, teams1y: 30 },
  { name: 'B', lat: 37.56, lon: 126.96, nights12: 20, teams1y: 10 },
  { name: 'C', lat: 37.55, lon: 127.05, nights12: 0, teams1y: 0 },
  { name: 'D', lat: 37.55, lon: 126.899, nights12: 5, teams1y: 2 },   // 마포 바로 밖(약 90m) → 가까운 구
  { name: 'E', lat: 35.1, lon: 129.0, nights12: 9, teams1y: 1 },       // 다른 시·도
  { name: 'F', lat: null, lon: null, nights12: 9 },
];

test('경계 파일 주소: 시·도 코드마다 하나', () => {
  assert.equal(sigunguUrl('KR-11'), 'app/data/kr_sigungu_KR-11.json');
  assert.equal(sigunguUrl('../x'), null);
});

test('좌표 → 구: 다각형 안, 바로 밖이면 가까운 구, 멀면 null', () => {
  assert.equal(districtOfPoint(126.95, 37.55, sg).full, '마포구');
  assert.equal(districtOfPoint(127.05, 37.55, sg).full, '종로구');
  assert.equal(districtOfPoint(126.899, 37.55, sg).full, '마포구');
  assert.equal(districtOfPoint(129.0, 35.1, sg), null);
  assert.equal(districtOfPoint(NaN, 37.5, sg), null);
});

test('공연장 → 구 배정 · 구별 합계(공연장 수·최근 12개월 공연 밤·팀 합)', () => {
  const by = assignDistricts(venues, sg);
  assert.equal(by.get('A'), '마포구');
  assert.equal(by.get('D'), '마포구');
  assert.equal(by.has('E'), false);
  assert.equal(by.has('F'), false);
  const agg = aggregateByDistrict(venues, by);
  assert.deepEqual(agg['마포구'], { venues: 3, nights: 125, teams: 42 });
  assert.deepEqual(agg['종로구'], { venues: 1, nights: 0, teams: 0 });
  assert.equal(agg['중구'], undefined);
});

test('구 면 SVG: 색 단계·이름표·고른 구 표시, 이름은 이스케이프', () => {
  const agg = aggregateByDistrict(venues, assignDistricts(venues, sg));
  const svg = districtPathsSvg(sg, agg, 'venues', { uid: 'rm1', selected: '마포구' });
  assert.equal((svg.match(/class="rm-district/g) || []).length, 3);
  assert.match(svg, /data-district="마포구"[^>]*id="rm1-d-11440"/);
  assert.match(svg, /rm-district lv-5 is-sel"/);           // 가장 큰 값 = 5단계, 고른 구
  assert.match(svg, /rm-district lv-0 is-dim"/);           // 기록 없음 = 0단계, 다른 구는 흐리게
  assert.match(svg, /aria-label="마포구 공연장 수 3곳/);
  const bad = districtPathsSvg({ ...sg, districts: [{ ...sg.districts[0], full: '<b>' }] }, {}, 'venues', { uid: 'x' });
  assert.ok(!bad.includes('<b>'));
});

test('구 라벨: 화면에서 너무 좁은 구는 이름을 빼고, 숫자는 고른 지표', () => {
  const agg = aggregateByDistrict(venues, assignDistricts(venues, sg));
  const project = (lon, lat) => [(lon - 126.9) * 100, (37.6 - lat) * 100];
  const wide = districtLabelsHtml(sg, agg, 'venues', [0, 0, 30, 10], { project, stageWidth: 900 });
  assert.equal((wide.match(/class="rm-dlabel[ "]/g) || []).length, 3);
  assert.match(wide, /마포<\/span><span class="rm-dlabel-num">3</);
  const narrow = districtLabelsHtml(sg, agg, 'venues', [0, 0, 300, 100], { project, stageWidth: 300 });
  assert.equal((narrow.match(/class="rm-dlabel[ "]/g) || []).length, 0);
});

test('구 확대 범위: 가장 큰 땅 + 그 구 공연장', () => {
  const b = districtZoomBbox(sg.districts[0], [{ lat: 37.61, lon: 126.95 }]);
  assert.deepEqual(b, [126.9, 37.5, 127.0, 37.61]);
});

test('구 말풍선: 세 숫자 + 누르면 확대 안내', () => {
  const html = districtTipHtml(sg.districts[0], { venues: 3, nights: 125, teams: 42 }, '서울');
  assert.match(html, /서울 마포구/);
  assert.match(html, /공연장 수 <strong>3<\/strong>곳/);
  assert.match(html, /눌러서/);
});

test('일반구(3단계): 시 안 구 배정 · 구 면은 data-sub', async () => {
  const { assignSubs } = await import('../../docs/app/components/district_layer.js');
  const city = {
    code: '48120', name: '창원', full: '창원시', bbox: [128.5, 35.1, 128.7, 35.3], at: [128.6, 35.2], rings: [square(128.5, 35.1, 0.2)],
    subs: [
      { code: '48121', name: '의창구', full: '의창구', bbox: [128.5, 35.1, 128.6, 35.3], rings: [[[128.5, 35.1], [128.6, 35.1], [128.6, 35.3], [128.5, 35.3], [128.5, 35.1]]] },
      { code: '48123', name: '성산구', full: '성산구', bbox: [128.6, 35.1, 128.7, 35.3], rings: [[[128.6, 35.1], [128.7, 35.1], [128.7, 35.3], [128.6, 35.3], [128.6, 35.1]]] },
    ],
  };
  const g = { code: 'KR-48', districts: [city] };
  const vs = [{ name: 'X', lat: 35.2, lon: 128.55 }, { name: 'Y', lat: 35.2, lon: 128.65 }, { name: 'Z', lat: 37.5, lon: 127 }];
  const byVenue = assignDistricts(vs, g);
  const bySub = assignSubs(vs, byVenue, g);
  assert.equal(bySub.get('X'), '의창구');
  assert.equal(bySub.get('Y'), '성산구');
  assert.equal(bySub.has('Z'), false);
  const svg = districtPathsSvg({ districts: city.subs }, aggregateByDistrict(vs, bySub), 'venues', { uid: 'r', attr: 'sub', idTag: 'u', selected: '의창구' });
  assert.match(svg, /data-sub="의창구"[^>]*id="r-u-48121"/);
  assert.ok(!svg.includes('data-district'));
});
