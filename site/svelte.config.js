// Evidence 기본 설정에 덧붙이는 사용자 설정 (Evidence가 자동으로 합쳐요).
// GitHub Pages는 docs/ 를 Jekyll로 처리해서 '_'로 시작하는 폴더(_app)를 빼 버려요.
// 기존 docs/ 사이트(마크다운 문서)를 건드리지 않으려고 .nojekyll 대신 폴더 이름을 바꿔요.
//
// kit.alias: 브랜드 아이콘 묶음(@steeze-ui/simple-icons, 약 4.8MB)을 머리말이 쓰는 4개짜리 대체 파일로.
// (원본은 이 앱이 쓰지 않는 데이터 연결 설정 화면 때문에 통째로 묶여요.) 경로는 .evidence/template 기준.
export default {
	kit: {
		appDir: 'app',
		alias: {
			'@steeze-ui/simple-icons': 'src/components/simple_icons_stub.js'
		}
	}
};
