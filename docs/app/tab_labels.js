// 팀·공연장 페이지 탭 글자 — views/team_tabs.js · views/venue.js 와 first_paint.js(엔진 전 뼈대)가 같이 쓴다.
// 순서는 state.js TEAM_TABS·VENUE_TABS 와 같다(tests/js/first_paint.test.mjs). 다른 모듈을 부르지 않는다.
export const TEAM_TAB_LABELS = Object.freeze({
  overview: '개요', gigs: '공연', videos: '영상', events: '사건', score: '점수', network: '관계', precedents: '선례',
});

/** 공연장 탭 — '출연 팀'은 화면에서 뒤에 팀 수를 붙인다 */
export const VENUE_TAB_LABELS = Object.freeze({ overview: '개요', teams: '출연 팀', gigs: '공연', flow: '흐름' });
