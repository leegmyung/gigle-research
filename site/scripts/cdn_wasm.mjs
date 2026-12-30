// 빌드 뒤처리: DuckDB wasm(eh 33MB·mvp 38MB)을 저장소에 넣지 않고 jsdelivr에서 받게 바꿔요.
// Evidence는 사용자 vite 설정을 받지 않아서, 빌드가 만든 '주소 한 줄짜리' 조각 파일을 고쳐요.
// - duckdb-eh.*.js / duckdb-mvp.*.js : const e="/…/assets/duckdb-eh.<해시>.wasm" → CDN 주소(정확한 버전)
// - assets/duckdb-*.wasm 지움, mvp 일꾼(workers/duckdb-browser-mvp.worker-*.js)도 지움(요즘 브라우저는 eh)
import { readdirSync, readFileSync, writeFileSync, rmSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const KINDS = new Set(['eh', 'mvp']);
const EXACT_VERSION = /^\d+\.\d+\.\d+$/;
const LOCAL_WASM = /"[^"]*\/duckdb-(eh|mvp)\.[A-Za-z0-9_-]+\.wasm"/g;

/** @param {string} version @param {'eh'|'mvp'} kind */
export function wasmCdnUrl(version, kind) {
	if (!EXACT_VERSION.test(version)) throw new Error(`버전을 정확히 적어 주세요: ${version}`);
	if (!KINDS.has(kind)) throw new Error(`모르는 종류: ${kind}`);
	return `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${version}/dist/duckdb-${kind}.wasm`;
}

/** 조각 코드 안 로컬 wasm 주소를 CDN으로. 바꿀 게 없으면 null */
export function rewriteWasmChunk(code, version) {
	if (!LOCAL_WASM.test(code)) return null;
	LOCAL_WASM.lastIndex = 0;
	return code.replace(LOCAL_WASM, (_, kind) => `"${wasmCdnUrl(version, kind)}"`);
}

const listIn = (dir) => (existsSync(dir) ? readdirSync(dir) : []);

/**
 * @param {string} buildDir 빌드 결과 폴더(docs/gigs)
 * @param {string} version @duckdb/duckdb-wasm 버전
 * @returns {{ rewritten: string[], removed: string[] }}
 */
export function applyCdnWasm(buildDir, version) {
	const im = join(buildDir, 'app', 'immutable');
	const chunkDir = join(im, 'chunks');
	const plan = listIn(chunkDir)
		.filter((n) => /^duckdb-(eh|mvp)\.[^.]+\.js$/.test(n))
		.map((n) => ({ name: n, code: rewriteWasmChunk(readFileSync(join(chunkDir, n), 'utf8'), version) }));
	// 먼저 다 확인하고 나서 바꿔요(중간에 멈추면 아무것도 안 바뀜)
	if (!plan.some((p) => p.name.startsWith('duckdb-eh.') && p.code)) {
		throw new Error('duckdb-eh 주소 조각을 찾지 못했어요. Evidence 버전이 바뀌었는지 확인해 주세요.');
	}
	const rewritten = [];
	for (const p of plan) {
		if (!p.code) continue;
		writeFileSync(join(chunkDir, p.name), p.code);
		rewritten.push(p.name);
	}
	const removed = [
		...listIn(join(im, 'assets')).filter((n) => /^duckdb-(eh|mvp)\..+\.wasm$/.test(n)).map((n) => join(im, 'assets', n)),
		...listIn(join(im, 'workers')).filter((n) => /^duckdb-browser-mvp\.worker/.test(n)).map((n) => join(im, 'workers', n))
	];
	for (const f of removed) rmSync(f);
	return { rewritten, removed };
}
