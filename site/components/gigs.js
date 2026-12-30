// 공연 찾기 앱 공용 도우미 — 화면(.md)에서 `$lib/gigs.js`로 불러 써요.
// 위치·취향은 이 기기 안에서만 계산하고 저장해요(서버로 보내지 않음).

export const FAV_KEY = 'gigle.favTeams';
const DAY_MS = 24 * 60 * 60 * 1000;
const EARTH_RADIUS_KM = 6371;
const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
const SATURDAY = 6;
const SUNDAY = 0;

const pad = n => String(n).padStart(2, '0');
const isoDay = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);

/** 'today' | 'weekend' | 'week'(기본) → { from, to } (YYYY-MM-DD, 양 끝 포함) */
export function dateRange(today, mode) {
  const base = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  if (mode === 'today') return { from: isoDay(base), to: isoDay(base) };
  if (mode === 'weekend') {
    if (base.getDay() === SUNDAY) return { from: isoDay(base), to: isoDay(base) };
    const sat = addDays(base, (SATURDAY - base.getDay() + 7) % 7);
    return { from: isoDay(sat), to: isoDay(addDays(sat, 1)) };
  }
  return { from: isoDay(base), to: isoDay(addDays(base, 6)) };
}

function toLocalDate(value) {
  if (value == null || value === '') return null;
  if (value instanceof Date) return value;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value));
  if (m) return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** '12월 31일 (목)' */
export function formatDay(value) {
  const d = toLocalDate(value);
  if (!d) return '';
  return `${d.getMonth() + 1}월 ${d.getDate()}일 (${WEEKDAYS[d.getDay()]})`;
}

/** 오늘부터 며칠 뒤인지(지난 날은 음수) */
export function daysFrom(today, value) {
  const d = toLocalDate(value);
  if (!d) return null;
  const a = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - a) / DAY_MS);
}

export function haversineKm(a, b) {
  const rad = x => (x * Math.PI) / 180;
  const dLat = rad(b.lat - a.lat);
  const dLon = rad(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_KM * Math.asin(Math.sqrt(h));
}

/** 좌표 있는 줄만, 가까운 순. 각 줄에 km를 붙인 새 객체를 돌려줘요. */
export function sortByDistance(rows, origin) {
  if (!origin || !rows) return [];
  return Array.from(rows)
    .filter(r => r.lat != null && r.lon != null)
    .map(r => ({ ...r, km: haversineKm(origin, { lat: Number(r.lat), lon: Number(r.lon) }) }))
    .sort((x, y) => x.km - y.km);
}

/** event_teams 줄 → Map(event_id → [{team_key, team_name}]) (순서 유지, 중복 제거) */
export function groupTeams(rows) {
  const out = new Map();
  if (!rows) return out;
  for (const r of Array.from(rows)) {
    const list = out.get(r.event_id) ?? [];
    if (list.some(t => t.team_key === r.team_key)) continue;
    out.set(r.event_id, [...list, { team_key: r.team_key, team_name: r.team_name }]);
  }
  return out;
}

export const sqlString = s => `'${String(s ?? '').replaceAll("'", "''")}'`;
export const sqlList = keys => (keys && keys.length ? `(${keys.map(sqlString).join(',')})` : '(NULL)');

export function readFavs(storage) {
  try {
    const v = JSON.parse(storage?.getItem(FAV_KEY) ?? '[]');
    return Array.isArray(v) ? v.filter(x => typeof x === 'string') : [];
  } catch {
    return [];
  }
}

export function writeFavs(storage, list) {
  try {
    storage?.setItem(FAV_KEY, JSON.stringify(list));
  } catch (err) {
    // 저장소가 꽉 찼거나 막힌 경우: 화면 상태만 유지하고 알려 둬요
    console.warn('내 취향을 저장하지 못했어요', err);
  }
}

export const toggleFav = (list, key) => (list.includes(key) ? list.filter(k => k !== key) : [...list, key]);

export const readQuery = (search, name) => new URLSearchParams(search || '').get(name) ?? '';
