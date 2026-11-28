/**
 * 공연장 페이지 머리 — 사진 대신 쓰는 것들 (docs/venue_photo_sources_2026-11-29.md 결론).
 *  ① 자체 좌표로 그린 작은 위치 그림: 시·도 윤곽 + 이 공연장 점 + 같은 동네(반경 2km) 공연장 흐린 점 (Natural Earth 경계, 외부 지도 타일 없음)
 *  ② '공식 계정에서 사진 보기 ↗' — 공식 인스타·누리집 링크만 (그림은 가져오지 않음)
 *  ③ 위키미디어 공용 사진 — config/venue_photos.json 에 저작자·라이선스·원본 링크가 다 있는 것만, 사진 아래 출처 줄
 * 브라우저 전용 모듈(DuckDB)을 불러오지 않아 node 테스트로 검사한다 (tests/js/venue_locator.test.mjs).
 */
import { escapeHtml, fmtInt } from '../ui.js';
import { boundaryPaths, fitViewBox, project, sidoOfVenue, zoomBbox } from '../components/region_map.js';

const ASPECT = 4 / 3;            // 위치 그림 가로:세로
const DOT_R = 0.018;             // 이 공연장 점 반지름 (그림 폭 대비)
const NEAR_R = 0.009;            // 이웃 공연장 점 반지름 (그림 폭 대비)
const NEAR_KM = 2;               // '같은 동네' = 이 공연장에서 2km 안 (서울 전체 400곳을 다 찍으면 점에 묻힌다)
const KM_PER_LAT = 110.57;
const KM_PER_LON_EQ = 111.32;

const hasNum = v => v !== null && v !== undefined && v !== '' && Number.isFinite(Number(v));
const r2 = n => Math.round(n * 100) / 100;
const venueHref = name => `#/venue/${encodeURIComponent(name)}`;

/** 두 좌표 사이 거리(km) — 짧은 거리용 평면 근사 */
function kmBetween(a, b) {
  const dy = (Number(a.lat) - Number(b.lat)) * KM_PER_LAT;
  const dx = (Number(a.lon) - Number(b.lon)) * KM_PER_LON_EQ * Math.cos((Number(a.lat) * Math.PI) / 180);
  return Math.hypot(dx, dy);
}

/** 같은 동네(반경 NEAR_KM)의 다른 공연장 — '@계정'·폐업·휴업·좌표 없음·자기 자신은 뺀다 */
function nearVenues(others, self) {
  return (Array.isArray(others) ? others : []).filter(v => v && v.name !== self.name
    && !String(v.name || '').startsWith('@')
    && v.status !== 'closed' && v.status !== 'paused'
    && hasNum(v.lat) && hasNum(v.lon) && kmBetween(v, self) <= NEAR_KM);
}

/**
 * 위치 그림 HTML. 좌표·지도·시·도 중 하나라도 없으면 ''.
 * @param {{ geo: object, venue: {name: string, city?: string, lat?: number, lon?: number}, others?: object[] }} opts
 */
export function venueLocatorHtml({ geo, venue, others = [] }) {
  if (!geo?.regions?.length || !venue || !hasNum(venue.lat) || !hasNum(venue.lon)) return '';
  const sido = sidoOfVenue(venue, geo);
  const region = geo.regions.find(r => r.name === sido);
  if (!region) return '';
  const near = nearVenues(others, venue);
  const vb = fitViewBox(zoomBbox(region, [venue]), ASPECT);
  const w = vb[2];
  // 이 시·도는 맨 뒤에 그려 윤곽이 이웃 시·도 선에 가리지 않게
  const paths = boundaryPaths(geo);
  const regionSvg = [...paths.filter(p => p.name !== sido), ...paths.filter(p => p.name === sido)]
    .map(p => `<path class="vloc-region${p.name === sido ? ' is-here' : ''}" data-sido="${escapeHtml(p.name)}" d="${p.d}"/>`).join('');
  const dots = near.map((v) => {
    const [x, y] = project(Number(v.lon), Number(v.lat));
    return `<a href="${venueHref(v.name)}"><circle class="vloc-dot is-near" cx="${r2(x)}" cy="${r2(y)}" r="${r2(w * NEAR_R)}"><title>${escapeHtml(v.name)}</title></circle></a>`;
  }).join('');
  const [sx, sy] = project(Number(venue.lon), Number(venue.lat));
  const ringR = project(Number(venue.lon), Number(venue.lat) - NEAR_KM / KM_PER_LAT)[1] - sy;   // 반경 2km 를 그림 단위로
  const ring = near.length ? `<circle class="vloc-ring" cx="${r2(sx)}" cy="${r2(sy)}" r="${r2(ringR)}"/>` : '';
  const name = escapeHtml(venue.name);
  const legend = near.length ? ` · 흐린 점 = ${NEAR_KM}km 안 공연장 ${fmtInt(near.length)}곳 (점선 원)` : '';
  return `
    <figure class="venue-locator">
      <svg class="vloc-svg" viewBox="${vb.map(r2).join(' ')}" role="img" aria-label="${escapeHtml(region.full)} 안 ${name} 위치">
        <g class="vloc-regions">${regionSvg}</g>
        ${ring}<g class="vloc-near">${dots}</g>
        <circle class="vloc-dot is-self" cx="${r2(sx)}" cy="${r2(sy)}" r="${r2(w * DOT_R)}"><title>${name}</title></circle>
      </svg>
      <figcaption class="vloc-cap small muted">${escapeHtml(region.full)} · 진한 점 = 이 공연장${legend}<br><span class="vloc-src">경계: Natural Earth(퍼블릭 도메인) · 좌표: 우리 공연장 목록</span></figcaption>
    </figure>`;
}

const SAFE_URL = /^https:\/\//i;
const NOT_OFFICIAL = /(^|\.)(indistreet\.com|indiego\.co\.kr|kopis\.or\.kr|namu\.wiki|naver\.com|wikipedia\.org|wikimedia\.org|tistory\.com|youtube\.com|google\.com|khan\.co\.kr|koreatimes\.co\.kr|timeout\.com|data\.go\.kr)$/i;

function hostOf(url) {
  try { return new URL(url).hostname.replace(/^www\./, ''); } catch { return ''; }
}

/** 공식 인스타 → 없으면 공식 누리집('공식'·'누리집' 메모, 중개·백과·기사 주소 제외). 없으면 null */
function officialUrl(sources) {
  const list = (Array.isArray(sources) ? sources : []).filter(s => s && SAFE_URL.test(String(s.url || '')));
  const ig = list.find(s => /(^|\.)instagram\.com$/.test(hostOf(s.url)));
  if (ig) return ig.url;
  const home = list.find(s => /공식|누리집|홈페이지/.test(String(s.note || '')) && hostOf(s.url) && !NOT_OFFICIAL.test(hostOf(s.url)));
  return home ? home.url : null;
}

/** '공식 계정에서 사진 보기 ↗' 링크 — 공식 인스타·누리집이 있을 때만 */
export function officialPhotoLinkHtml(sources) {
  const url = officialUrl(sources);
  if (!url) return '';
  return `<a class="venue-photo-link" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" title="공연장 사진은 공연장(또는 사진가)의 저작물이라 옮겨 싣지 않고 공식 계정으로 보냅니다">공식 계정에서 사진 보기 ↗</a>`;
}

const IMG_HOST = /^https:\/\/(upload|thumb)\.wikimedia\.org\//;
const PAGE_HOST = /^https:\/\/commons\.wikimedia\.org\/wiki\/File:/;
const FREE_LICENSE = /^(CC BY(-SA)? \d\.\d|CC0|Public domain)/i;
const LICENSE_HOST = /^https:\/\/creativecommons\.org\//;

/** 화면에 내도 되는 공용 사진인가 — 썸네일·원본 문서가 공용 주소이고 저작자·자유 라이선스가 적혀 있을 때만 */
export function isUsablePhoto(photo) {
  return Boolean(photo && IMG_HOST.test(String(photo.thumb || '')) && PAGE_HOST.test(String(photo.url || ''))
    && String(photo.artist || '').trim() && FREE_LICENSE.test(String(photo.license || '').trim()));
}

/** 공용 사진 + 출처 줄 "사진: 저작자 · 라이선스 · 위키미디어 공용(원본 링크)" */
export function venuePhotoHtml(photo, venueName) {
  if (!isUsablePhoto(photo)) return '';
  const lic = escapeHtml(photo.license);
  const licHtml = LICENSE_HOST.test(String(photo.license_url || ''))
    ? `<a href="${escapeHtml(photo.license_url)}" target="_blank" rel="noopener noreferrer">${lic}</a>` : lic;
  const caption = photo.caption ? `${escapeHtml(photo.caption)}<br>` : '';
  return `
    <figure class="venue-photo">
      <img src="${escapeHtml(photo.thumb)}" alt="${escapeHtml(venueName)} 사진" loading="lazy" decoding="async">
      <figcaption class="small muted">${caption}사진: ${escapeHtml(photo.artist)} · ${licHtml} · <a href="${escapeHtml(photo.url)}" target="_blank" rel="noopener noreferrer">위키미디어 공용</a></figcaption>
    </figure>`;
}
