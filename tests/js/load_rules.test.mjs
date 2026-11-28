// 첫 진입 시간·받은 양 재기 규칙 (tests/e2e/load_rules.mjs) — 순수 함수 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { networkProfile, fileLabel, summarizeTransfers, compareRuns, median } from '../e2e/load_rules.mjs';

test('12Mbps 망 흉내: 초당 바이트로 바꿈', () => {
  const p = networkProfile(12, 40);
  assert.equal(p.downloadThroughput, 1_500_000);
  assert.equal(p.latency, 40);
  assert.equal(p.offline, false);
  assert.ok(p.uploadThroughput > 0);
});

test('파일 이름: 주소의 물음표 뒤는 버리고 마지막 두 칸', () => {
  assert.equal(fileLabel('http://127.0.0.1:8792/lab/data/signals.csv?v=2026'), 'data/signals.csv');
  assert.equal(fileLabel('https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@1.29.0/dist/duckdb-eh.wasm'), 'dist/duckdb-eh.wasm');
  assert.equal(fileLabel('http://127.0.0.1:8792/dashboard.html'), 'dashboard.html');
});

test('받은 양 합치기: 같은 파일은 더하고 큰 순서, 바깥(CDN)은 따로', () => {
  const s = summarizeTransfers([
    { url: 'http://127.0.0.1:1/lab/data/signals.csv', bytes: 1000 },
    { url: 'http://127.0.0.1:1/lab/data/teams.csv', bytes: 300 },
    { url: 'http://127.0.0.1:1/lab/data/signals.csv?x=1', bytes: 10 },
    { url: 'https://cdn.jsdelivr.net/npm/x/dist/duckdb-eh.wasm', bytes: 5000 },
    { url: 'data:image/png;base64,AAA', bytes: 99 },
  ], { localHost: '127.0.0.1:1', top: 2 });
  assert.equal(s.totalBytes, 6310, 'data: 주소는 뺌');
  assert.equal(s.localBytes, 1310);
  assert.equal(s.externalBytes, 5000);
  assert.deepEqual(s.top, [{ name: 'dist/duckdb-eh.wasm', bytes: 5000 }, { name: 'data/signals.csv', bytes: 1010 }]);
  assert.equal(s.requests, 4);
});

test('가운데 값', () => {
  assert.equal(median([3, 1, 2]), 2);
  assert.equal(median([4, 1, 3, 2]), 2.5);
  assert.equal(median([]), null);
});

test('전후 비교: 경로마다 시간·받은 양 차이', () => {
  const rows = compareRuns(
    [{ route: 'home', ms: 4000, totalBytes: 6_000_000 }, { route: 'team', ms: 5000, totalBytes: 7_000_000 }],
    [{ route: 'home', ms: 3000, totalBytes: 5_000_000 }],
  );
  assert.deepEqual(rows[0], { route: 'home', beforeMs: 4000, afterMs: 3000, deltaMs: -1000, beforeBytes: 6_000_000, afterBytes: 5_000_000, deltaBytes: -1_000_000 });
  assert.equal(rows[1].afterMs, null, '뒤에 없으면 빈칸');
  assert.equal(rows[1].deltaMs, null);
});
