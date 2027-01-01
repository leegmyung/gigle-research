// site/build → docs/gigs (GitHub Pages 아래 /gigle-research/gigs/)
// docs/gigs 안만 지우고 다시 채워요. 다른 docs/ 파일은 건드리지 않아요.
import { cpSync, existsSync, rmSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { applyCdnWasm } from './cdn_wasm.mjs';
import { applyKoLabels } from './ko_labels.mjs';

const src = resolve('build');
const dest = resolve('..', 'docs', 'gigs');

if (!existsSync(join(src, 'index.html'))) {
	console.error('site/build/index.html 이 없어요. 먼저 evidence build 를 실행해 주세요.');
	process.exit(1);
}
if (!dest.endsWith(join('docs', 'gigs'))) {
	console.error(`복사 대상이 이상해요: ${dest}`);
	process.exit(1);
}
rmSync(dest, { recursive: true, force: true });
cpSync(src, dest, { recursive: true });

// DuckDB wasm은 저장소 대신 CDN에서(설치된 버전 그대로 고정)
const duckdbPkg = resolve('node_modules', '@duckdb', 'duckdb-wasm', 'package.json');
const duckdbVersion = JSON.parse(readFileSync(duckdbPkg, 'utf8')).version;
const cdn = applyCdnWasm(dest, duckdbVersion);
console.log(`DuckDB wasm ${duckdbVersion}: CDN으로 바꾼 조각 ${cdn.rewritten.length}개, 지운 파일 ${cdn.removed.length}개`);

// Evidence 기본 메뉴·버튼 영어 글자 → 한국어 (설정이 없어 빌드 결과에서 바꿔요)
const ko = applyKoLabels(dest);
console.log(`메뉴 글자 한국어로: 파일 ${ko.files}개 (${Object.entries(ko.hits).filter(([, n]) => n).map(([k, n]) => `${k} ${n}`).join(', ')})`);

const sizeOf = (dir) =>
	readdirSync(dir).reduce((sum, name) => {
		const p = join(dir, name);
		const st = statSync(p);
		return sum + (st.isDirectory() ? sizeOf(p) : st.size);
	}, 0);
const mb = (n) => (n / 1024 / 1024).toFixed(1);
console.log(`docs/gigs 에 복사했어요: 전체 ${mb(sizeOf(dest))}MB (데이터 ${mb(sizeOf(join(dest, 'data')))}MB)`);
