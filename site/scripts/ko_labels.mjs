// 빌드 뒤처리: Evidence 기본 메뉴·버튼의 영어 글자를 한국어로 바꿔요.
// Evidence에는 글자 바꾸기 설정이 없어서, 빌드된 js·html 안의 해당 글자만 정확히 골라 바꿔요.
// 코드 이름(setAppearance 등)은 건드리지 않게 따옴표·백틱·태그 경계가 있는 글자만 바꿔요.
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { extname, join } from 'node:path';

/** [이름, 찾을 글자(정규식), 바꿀 글자, 꼭 있어야 하나] — Evidence를 올렸을 때 글자가 사라지면 빌드를 멈춰 알게 해요 */
const RULES = [
	['print', /`Print PDF(?=\s)/g, '`PDF로 인쇄', true],
	['appearance', /`Appearance(?=\s)/g, '`화면 모드', true],
	['theme', /"System":(\w+)==="light"\?"Light":"Dark"/g, '"기기 설정":$1==="light"?"밝게":"어둡게"', true],
	['menu', /"aria-label":"Menu"/g, '"aria-label":"더보기 메뉴"', false],
	['openSidebar', /(["`>])Open sidebar(?=["`<])/g, '$1메뉴 열기', true],
	['closeSidebar', /(["`>])Close sidebar(?=["`<])/g, '$1메뉴 닫기', false],
	['appError', /(["`>])Application Error(?=["`<])/g, '$1화면을 열지 못했어요', false],
	['errorDetails', /(["`>])Error Details(?=["`<])/g, '$1자세한 오류', false],
	['notFound', /(["`>])Page Not Found(?=["`<])/g, '$1페이지를 찾을 수 없어요', false],
	['noResults', /(["`>])No Results(?=["`<])/g, '$1결과가 없어요', false]
];

/** 글 하나에 규칙을 적용해 { text, hits: {이름: 바꾼 수} } 를 돌려줘요 */
export function koLabelText(text) {
	const hits = Object.fromEntries(RULES.map(([name]) => [name, 0]));
	const out = RULES.reduce(
		(acc, [name, re, to]) =>
			acc.replace(re, (...m) => {
				hits[name] += 1;
				return to.replace('$1', typeof m[1] === 'string' ? m[1] : '');
			}),
		text
	);
	return { text: out, hits };
}

const listFiles = (dir) =>
	readdirSync(dir).flatMap((name) => {
		const p = join(dir, name);
		return statSync(p).isDirectory() ? listFiles(p) : [p];
	});

/** 빌드 폴더의 js·html 전부에 적용. 꼭 있어야 할 글자를 하나라도 못 찾으면 에러 */
export function applyKoLabels(buildDir) {
	const total = Object.fromEntries(RULES.map(([name]) => [name, 0]));
	let files = 0;
	for (const p of listFiles(buildDir)) {
		if (!['.js', '.html'].includes(extname(p))) continue;
		const before = readFileSync(p, 'utf8');
		const { text, hits } = koLabelText(before);
		if (text === before) continue;
		writeFileSync(p, text);
		files += 1;
		for (const [k, v] of Object.entries(hits)) total[k] += v;
	}
	const missing = RULES.filter(([name, , , required]) => required && total[name] === 0).map(([name]) => name);
	if (missing.length) {
		throw new Error(`한국어로 바꿀 메뉴 글자를 못 찾았어요(Evidence 버전이 바뀌었나요?): ${missing.join(', ')}`);
	}
	return { files, hits: total };
}
