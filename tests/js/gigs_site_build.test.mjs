// 새 공연 찾기 앱 빌드 뒤처리 — DuckDB wasm을 저장소 대신 CDN(버전 고정)에서 받게 바꾸기 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, existsSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { wasmCdnUrl, rewriteWasmChunk, applyCdnWasm } from '../../site/scripts/cdn_wasm.mjs';

test('wasmCdnUrl: jsdelivr 정확한 버전', () => {
  assert.equal(wasmCdnUrl('1.32.0', 'eh'), 'https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@1.32.0/dist/duckdb-eh.wasm');
  assert.throws(() => wasmCdnUrl('latest', 'eh'));
  assert.throws(() => wasmCdnUrl('1.32.0', 'coi'));
});

test('rewriteWasmChunk: 로컬 wasm 주소 → CDN, 아니면 null', () => {
  const eh = 'const e="/gigle-research/gigs/app/immutable/assets/duckdb-eh.9ubY-jlA.wasm";export{e as default};';
  assert.equal(rewriteWasmChunk(eh, '1.32.0'),
    'const e="https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@1.32.0/dist/duckdb-eh.wasm";export{e as default};');
  const mvp = 'const s="/x/assets/duckdb-mvp.BP0pRkMH.wasm";export{s as default};';
  assert.match(rewriteWasmChunk(mvp, '1.32.0'), /duckdb-wasm@1\.32\.0\/dist\/duckdb-mvp\.wasm/);
  assert.equal(rewriteWasmChunk('const a=1;', '1.32.0'), null);
});

function fakeBuild() {
  const dir = mkdtempSync(join(tmpdir(), 'gigs-build-'));
  const im = join(dir, 'app', 'immutable');
  for (const d of ['chunks', 'assets', 'workers']) mkdirSync(join(im, d), { recursive: true });
  writeFileSync(join(im, 'chunks', 'duckdb-eh.AAA.js'), 'const e="/b/app/immutable/assets/duckdb-eh.111.wasm";export{e as default};');
  writeFileSync(join(im, 'chunks', 'duckdb-mvp.BBB.js'), 'const s="/b/app/immutable/assets/duckdb-mvp.222.wasm";export{s as default};');
  writeFileSync(join(im, 'chunks', 'other.CCC.js'), 'const x=1;');
  writeFileSync(join(im, 'assets', 'duckdb-eh.111.wasm'), 'wasm');
  writeFileSync(join(im, 'assets', 'duckdb-mvp.222.wasm'), 'wasm');
  writeFileSync(join(im, 'workers', 'duckdb-browser-eh.worker-X.js'), 'w');
  writeFileSync(join(im, 'workers', 'duckdb-browser-mvp.worker-Y.js'), 'w');
  return { dir, im };
}

test('applyCdnWasm: 주소 바꾸고 wasm·mvp 일꾼 파일 지움, eh 일꾼은 남김', () => {
  const { dir, im } = fakeBuild();
  try {
    const r = applyCdnWasm(dir, '1.32.0');
    assert.deepEqual(r.rewritten.sort(), ['duckdb-eh.AAA.js', 'duckdb-mvp.BBB.js']);
    assert.equal(r.removed.length, 3);
    assert.match(readFileSync(join(im, 'chunks', 'duckdb-eh.AAA.js'), 'utf8'), /cdn\.jsdelivr\.net/);
    assert.equal(existsSync(join(im, 'assets', 'duckdb-eh.111.wasm')), false);
    assert.equal(existsSync(join(im, 'workers', 'duckdb-browser-mvp.worker-Y.js')), false);
    assert.equal(existsSync(join(im, 'workers', 'duckdb-browser-eh.worker-X.js')), true);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('applyCdnWasm: eh 주소 조각을 못 찾으면 멈춤(아무것도 안 지움)', () => {
  const { dir, im } = fakeBuild();
  try {
    writeFileSync(join(im, 'chunks', 'duckdb-eh.AAA.js'), 'const e=somethingElse;');
    assert.throws(() => applyCdnWasm(dir, '1.32.0'), /eh/);
    assert.equal(existsSync(join(im, 'assets', 'duckdb-eh.111.wasm')), true);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
