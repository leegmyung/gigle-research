/**
 * 지도 공용 계산 (시·도 지도 region_map.js · 시·군·구 층 district_layer.js 가 같이 씀) — 투영·경로·점-다각형·색 단계·확대 범위·지표 이름.
 * 라이브러리 없이 위도 36도 기준 등장방형 투영(한국 정도 넓이에서는 충분히 반듯하다). 다른 앱 모듈을 부르지 않는다.
 */

export const METRICS = Object.freeze({
  venues: { label: '공연장 수', unit: '곳', desc: '공연 기록이 있는 공연장' },
  nights: { label: '최근 12개월 공연 밤', unit: '일', desc: '최근 12개월 공연 날짜 수(같은 날·같은 공연장 = 1)' },
  teams: { label: '활동 팀 수', unit: '팀', desc: '최근 1년 이 지역 무대에 선 팀(도시·공연장별 합이라 한 팀이 두 번 셀 수 있음)' },
});

const LON0 = 124.4;
const LAT0 = 38.75;
const SCALE = 100; // 1도 = 100 단위
const KX = Math.cos((36 * Math.PI) / 180);
export const MIN_VIEW_W = 30; // 시·도 확대 최소 폭(단위) — 아주 작은 시·도도 너무 크게 키우지 않게

export const hasNum = v => v !== null && v !== undefined && v !== '' && Number.isFinite(Number(v));
export const r1 = n => Math.round(n * 10) / 10;
export const fmt = n => Number(n || 0).toLocaleString('ko-KR');

/** [경도, 위도] → SVG 좌표 [x, y] (북쪽이 위) */
export function project(lon, lat) {
  return [(lon - LON0) * KX * SCALE, (LAT0 - lat) * SCALE];
}

/** 고리 목록 → SVG 경로 d (구멍은 fill-rule: evenodd 로) */
export function ringsPath(rings) {
  return rings.map(r => `M${r.map(([x, y]) => project(x, y).map(r1).join(',')).join('L')}Z`).join('');
}

/** 짝·홀 규칙 점-다각형 검사 (구멍 고리도 같이 넘기면 구멍 안은 false) */
export function pointInRings(lon, lat, rings) {
  let inside = false;
  for (const ring of rings) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i];
      const [xj, yj] = ring[j];
      if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
    }
  }
  return inside;
}

/** 색 단계 0(기록 없음)~5 — 로그 눈금(서울이 너무 커서 고른 눈금이면 지방이 다 옅어진다) */
export function colorLevel(v, max) {
  if (!(Number(v) > 0) || !(Number(max) > 0)) return 0;
  return Math.min(5, 1 + Math.floor((4 * Math.log1p(v)) / Math.log1p(max) + 1e-9));
}

/** 단계 L 이 시작하는 값(범례용) */
export function levelFloor(level, max) {
  return level <= 1 ? 1 : Math.ceil(Math.expm1(((level - 1) * Math.log1p(max)) / 4) - 1e-6);
}

/** 경위도 범위 → 틀 비율(가로/세로)에 맞춘 viewBox [x, y, w, h]. minW = 최소 폭(단위) */
export function fitViewBox(bbox, aspect, pad = 0.08, minW = MIN_VIEW_W) {
  const [x0, y0] = project(bbox[0], bbox[3]);
  const [x1, y1] = project(bbox[2], bbox[1]);
  let w = Math.max((x1 - x0) * (1 + 2 * pad), minW);
  let h = (y1 - y0) * (1 + 2 * pad);
  if (w / h < aspect) w = h * aspect;
  else h = w / aspect;
  return [(x0 + x1) / 2 - w / 2, (y0 + y1) / 2 - h / 2, w, h];
}

export const ringArea = r => Math.abs(r.reduce((s, [x1, y1], i) => (i ? s + r[i - 1][0] * y1 - x1 * r[i - 1][1] : s), 0));
export const biggestRing = region => [...region.rings].sort((p, q) => ringArea(q) - ringArea(p))[0];

/** 확대할 범위 [서, 남, 동, 북] — 가장 큰 땅 + 그 안의 공연장 점(멀리 떨어진 작은 섬까지 넣으면 본토가 너무 작아진다) */
export function zoomBbox(region, pts = []) {
  const ring = biggestRing(region);
  const ok = pts.filter(p => hasNum(p.lon) && hasNum(p.lat));
  const xs = [...ring.map(([x]) => x), ...ok.map(p => Number(p.lon))];
  const ys = [...ring.map(([, y]) => y), ...ok.map(p => Number(p.lat))];
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}
