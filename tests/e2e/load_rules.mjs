// 첫 진입 시간·받은 양 재기 규칙 — 순수 함수 (tests/js/load_rules.test.mjs). 재는 쪽은 tests/e2e/load_timing.mjs.

const UPLOAD_SHARE = 0.25;   // 올리는 속도는 받는 속도의 1/4 로 (집 인터넷 흉내)

/** Network.emulateNetworkConditions 인자 — mbps(받는 속도), 지연(ms) */
export function networkProfile(mbps, latencyMs) {
  const bytesPerSec = (mbps * 1_000_000) / 8;
  return { offline: false, latency: latencyMs, downloadThroughput: bytesPerSec, uploadThroughput: bytesPerSec * UPLOAD_SHARE };
}

/** 'http://h/lab/data/signals.csv?v=1' → 'data/signals.csv' */
export function fileLabel(url) {
  const path = String(url).split(/[?#]/)[0].replace(/^[a-z]+:\/\/[^/]+/i, '');
  return path.split('/').filter(Boolean).slice(-2).join('/');
}

function hostOf(url) {
  const m = /^[a-z]+:\/\/([^/]+)/i.exec(String(url));
  return m ? m[1] : '';
}

/**
 * @param {{url: string, bytes: number}[]} list  응답마다 받은 바이트(압축된 그대로)
 * @param {{localHost?: string, top?: number}} opts
 */
export function summarizeTransfers(list, { localHost = '', top = 8 } = {}) {
  const byName = new Map();
  let localBytes = 0;
  let externalBytes = 0;
  let requests = 0;
  for (const { url, bytes } of list || []) {
    if (!/^https?:/i.test(String(url))) continue;          // data:·blob: 은 받은 게 아님
    const b = Number(bytes) || 0;
    requests += 1;
    if (hostOf(url) === localHost) localBytes += b; else externalBytes += b;
    const name = fileLabel(url);
    byName.set(name, (byName.get(name) || 0) + b);
  }
  const sorted = [...byName.entries()].map(([name, bytes]) => ({ name, bytes })).sort((a, b) => b.bytes - a.bytes);
  return { totalBytes: localBytes + externalBytes, localBytes, externalBytes, requests, top: sorted.slice(0, top) };
}

export function median(xs) {
  const v = [...(xs || [])].sort((a, b) => a - b);
  if (!v.length) return null;
  const mid = Math.floor(v.length / 2);
  return v.length % 2 ? v[mid] : (v[mid - 1] + v[mid]) / 2;
}

/** 경로마다 전후 시간·받은 양 */
export function compareRuns(before, after) {
  const afterBy = new Map((after || []).map(r => [r.route, r]));
  return (before || []).map(b => {
    const a = afterBy.get(b.route);
    return {
      route: b.route,
      beforeMs: b.ms, afterMs: a ? a.ms : null, deltaMs: a ? a.ms - b.ms : null,
      beforeBytes: b.totalBytes, afterBytes: a ? a.totalBytes : null, deltaBytes: a ? a.totalBytes - b.totalBytes : null,
    };
  });
}
