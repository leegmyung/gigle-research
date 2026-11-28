/**
 * 사용 안내 #/help 내용 (2026-11-29 지금 화면에 맞게 다시 씀). 5분 안에 읽는 길이, 스크린샷 대신 화면·단추 이름.
 * 그리는 곳: docs/app/views/help.js · 시험: tests/js/help_content.test.mjs (메뉴 빠짐·길이·쉬운 말)
 */

/** 아침 10분 사용법 — 이 순서로 세 화면 */
export const MORNING_STEPS = Object.freeze([
  { href: '#/home', label: '홈', minutes: '2분',
    text: "맨 위 '지금 확인할 것'을 읽어요. 줄마다 오른쪽 단추(팀 보기 · 모두 보기)로 바로 가고, 흐린 글자 링크는 근거예요." },
  { href: '#/review', label: '검수', minutes: '6분',
    text: "맨 위 '오늘 먼저 볼 20개'만 해요. 근거 링크를 열어 보고 맞음 · 틀림 · 모름을 누르면 끝 — 다 하면 '검수 결과 내보내기'로 넘겨요." },
  { href: '#/mine', label: '내 목록', minutes: '2분',
    text: "관심 팀 탭에서 지난 7일 새 신호·순위 변화를 봐요. 관심 팀이 없으면 '☆ 추천 5팀 모두 담기'부터." },
]);

/** 왼쪽 메뉴 — 화면 이름과 그 화면에서 먼저 볼 것 */
export const HELP_MENUS = Object.freeze([
  { label: '홈', href: '#/home', text: "지금 확인할 것 → 이번 주 볼 신인 5팀 → 떠오르는 5·갓 데뷔 5 → 다가오는 공연. '이번 주 숫자 · 알림 요약'은 접혀 있어요." },
  { label: '발굴', href: '#/discover', text: "후보 표. 위 프리셋 5개(갓 데뷔 · 언급 전 신인 · 선정 직후 · 지방 씬 · 떠오르는 팀)나 '+ 필터 추가'로 거르고, '☆ 이 조건 담기'로 저장." },
  { label: '차트', href: '#/charts', text: '정의가 정해진 순위표 — 전체 · 장르별 · 도시별 · 떠오르는 · 갓 데뷔 탭.' },
  { label: '공연장', href: '#/venues', text: "목록·지도. 기본은 인디 공연장, '대형·대중 공연장 보기'를 켜면 함께. 공연장 페이지는 개요 · 출연 팀 · 공연 · 흐름 탭." },
  { label: '도시', href: '#/cities', text: "지역 지도와 도시별 씬. '인디 공연장만 / 전체 공연장'으로 바꿔 봐요." },
  { label: '페스티벌', href: '#/festivals', text: '큰 페스티벌 라인업과 그 뒤 수상·선정으로 이어진 팀.' },
  { label: '알림', href: '#/alerts', text: "알림 센터. 칩으로 종류를 고르고 '관심 팀·구독 공연장만'으로 좁혀요. '늦게 확인'은 몇 달 전 일을 이번에 알게 된 것." },
  { label: '검수', href: '#/review', text: '자동으로 판단하기 어려운 팀을 사람이 확인하는 곳. 이유 칩(동명 위험 · 기성 의심 · 신인 미확인 …)마다 10줄씩 먼저 보여요.' },
  { label: '내 목록', href: '#/mine', text: '☆ 담기로 담은 관심 팀 · 구독 공연장 · 저장한 필터.' },
  { label: '검증 (고급)', href: '#/verify/backtest', text: '점수가 얼마나 맞았는지(점수 검증), 데이터 수집·품질, SQL 직접 실행. 화면 아래 "근거:" 줄이 여기로 이어져요.' },
]);

/** 자주 쓰는 흐름 */
export const HELP_FLOWS = Object.freeze([
  { title: '한 팀 자세히 보기',
    text: "팀 이름을 누르면 팀 페이지. 개요 탭의 '지금까지'(첫 발매 → 첫 공연 → 응모 → 선정 → 큰 무대)를 보고, 점을 누르면 사건 탭, 공연 탭에선 최근 공연(KOPIS 꼬리표 · 서울 밖은 주황 도시 칩)." },
  { title: '조건을 저장해 매주 받기',
    text: "발굴에서 조건을 걸고 '☆ 이 조건 담기' → 다음부터 홈 '내 저장 필터에 새로 들어온 팀'과 내 목록에 새 팀이 떠요." },
  { title: '틀린 것 알리기',
    text: "팀·공연장 정보가 틀리면 그 화면 아래 '데이터 오류 신고 ↗'(공개 이슈 — 연락처는 적지 마세요). 화면 쓰기·디자인 의견은 오른쪽 아래 '개발 중 의견' 단추(개발 중 임시)." },
]);

/** 꼬리표 뜻 — [이름, CSS 클래스, 뜻] */
export const HELP_TAGS = Object.freeze([
  ['검수 필요', 'review-badge', '사람이 확인할 이유가 있는 팀. 누르면 검수 화면으로.'],
  ['검증 대기', 'role-badge is-pending', '아직 성적을 못 재서 점수에 안 쓰는 출처(벅스 신보 · KOPIS · 응모 등). 흐리게 보여요.'],
  ['응모', 'src-tag is-apply', '헬로루키 등에 응모만 한 기록 — 선정은 아님.'],
  ['KOPIS', 'src-tag is-kopis', '공연예술통합전산망에 등록된 공연(예매처가 있는 공연).'],
  ['신인 미확인', 'tag-pill tag-unverified', '첫 발매일을 못 찾아 진짜 신인인지 아직 확실하지 않음.'],
  ['추정', 'genre-inferred-tag', '장르를 같이 나온 팀·리뷰로 짐작함.'],
]);

export const HELP_KEYS = Object.freeze([
  ['/', '어디서든 위쪽 검색창 (팀 · 공연장 · 도시 · 페스티벌)'],
  ['↑ ↓ · Enter', '검색 결과 고르기 · 열기'],
  ['Esc', '검색 결과·휴대폰 메뉴 닫기'],
]);

/** 화면에 보이는 글을 한 줄로 — 길이·쉬운 말 시험용 */
export function helpPlainText() {
  return [
    ...MORNING_STEPS.map(s => `${s.label} ${s.minutes} ${s.text}`),
    ...HELP_MENUS.map(m => `${m.label} ${m.text}`),
    ...HELP_FLOWS.map(f => `${f.title} ${f.text}`),
    ...HELP_TAGS.map(([l, , d]) => `${l} ${d}`),
    ...HELP_KEYS.map(([k, d]) => `${k} ${d}`),
  ].join('\n');
}
