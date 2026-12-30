// '비슷한 팀' 읽기 — scripts/taste_als.py 가 만든 docs/data/similar/<팀 키 sha1 앞 2글자>.json
// 파일 모양: {"팀 키": [["이웃 키", 0.873], …]} (이웃 30, 점수 높은 순). 필요한 조각(파일)만 받아요.

const enc = new TextEncoder();

/** 팀 키(UTF-8)의 sha1 16진수 앞 2글자 = 조각 파일 이름 */
export async function shardOf(key) {
  const buf = await globalThis.crypto.subtle.digest('SHA-1', enc.encode(String(key)));
  return [...new Uint8Array(buf).slice(0, 1)].map(b => b.toString(16).padStart(2, '0')).join('');
}

/** 앱 주소(/gigle-research/gigs) 옆의 /gigle-research/data/similar */
export function similarDir(base) {
  const trimmed = String(base ?? '').replace(/\/+$/, '');
  const parent = trimmed.slice(0, trimmed.lastIndexOf('/') + 1).replace(/\/+$/, '');
  return `${parent}/data/similar`;
}

/**
 * 팀마다 이웃 목록을 받아요. 같은 조각은 한 번만 받고, 실패한 조각 이름은 failed 로 돌려줘요.
 * @returns {Promise<{neighbors: Map<string, Array<[string, number]>>, failed: string[]}>}
 */
export async function loadNeighbors(keys, { base, fetchFn = globalThis.fetch } = {}) {
  const unique = [...new Set(keys ?? [])];
  const shardByKey = new Map(await Promise.all(unique.map(async key => [key, await shardOf(key)])));
  const shards = new Set(shardByKey.values());
  const dir = similarDir(base);
  const results = await Promise.all([...shards].map(async s => {
    try {
      const res = await fetchFn(`${dir}/${s}.json`);
      if (!res.ok) return [s, null];
      return [s, await res.json()];
    } catch {
      return [s, null];
    }
  }));
  const failed = results.filter(([, data]) => data == null).map(([s]) => s);
  const byShard = new Map(results);
  const neighbors = new Map(unique.map(key => {
    const data = byShard.get(shardByKey.get(key));
    return [key, Array.isArray(data?.[key]) ? data[key] : []];
  }));
  return { neighbors, failed };
}

/**
 * 고른 팀들의 이웃을 하나로 모아요: 팀마다 앞 perFav 개, 고른 팀은 빼고, 겹치면 점수 높은 쪽 출처.
 * @returns {Array<{key: string, from: string, score: number}>} 점수 높은 순
 */
export function pickSimilar(neighbors, favs, { perFav = 10 } = {}) {
  const favSet = new Set(favs ?? []);
  const best = new Map();
  for (const fav of favs ?? []) {
    for (const [key, score] of (neighbors.get(fav) ?? []).slice(0, perFav)) {
      if (favSet.has(key)) continue;
      const prev = best.get(key);
      if (!prev || score > prev.score) best.set(key, { key, from: fav, score });
    }
  }
  return [...best.values()].sort((a, b) => b.score - a.score);
}

/** 이웃 키 순서대로, 표(rows: team_key 칸)에 있는 팀만 앞 n개 */
export function rankByKeys(rows, keys, n) {
  const byKey = new Map(Array.from(rows ?? []).map(r => [r.team_key, r]));
  return (keys ?? []).filter(k => byKey.has(k)).slice(0, n).map(k => byKey.get(k));
}

const HANGUL_FIRST = 0xac00;
const HANGUL_LAST = 0xd7a3;
const JONG_COUNT = 28;

/** '○○와/과' — 마지막 글자 받침에 맞춰 붙여요 ("실리카겔과", "아도이와") */
export function withWa(name) {
  const text = String(name ?? '');
  const code = text.charCodeAt(text.length - 1);
  const hasBatchim = code >= HANGUL_FIRST && code <= HANGUL_LAST && (code - HANGUL_FIRST) % JONG_COUNT !== 0;
  return `${text}${hasBatchim ? '과' : '와'}`;
}
