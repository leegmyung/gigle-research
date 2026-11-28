// '내 목록' 담기 단추 글자 — ui.js watchButtonHtml 과 first_paint.js(미리 그린 화면에 담은 상태 반영)가 같이 쓴다.
// 다른 모듈을 부르지 않는다(first_paint.js 가 DB 엔진 전에 따로 실행되므로).
export const WATCH_LABELS = Object.freeze({ off: '담기', on: '담음', tip: '내 목록에 담기 — 새 소식이 홈·알림에 모여요' });
