// 화면 상태 저장소. Evidence는 SQL 블록을 화면 코드보다 먼저 두기 때문에,
// SQL 안 ${...}에 쓸 값은 여기(import는 맨 앞으로 올라감)에서 만든 store로 넘겨요.
import { writable } from 'svelte/store';

export const weekPeriod = writable('week'); // 이번 주 화면: today | weekend | week
export const artistKey = writable(''); // 주소 ?team=
export const artistQ = writable(''); // 아티스트 검색어
export const venueKey = writable(''); // 주소 ?v=
export const venueQ = writable(''); // 공연장 검색어
export const favTeams = writable([]); // 내 취향(이 브라우저 localStorage와 같이 움직임)
export const mineQ = writable(''); // 내 취향 팀 찾기
export const nearOrigin = writable(null); // { lat, lon, label } — 이 기기 안에서만

// 기본은 인디 공연장만. '대형·공공 공연도 보기'를 켜면 KOPIS 대형·공공 공연도 함께 보여요.
// 세 화면(이번 주·내 근처·공연장)이 같은 값을 써요. 브라우저에 기억해 둬요.
export const showMajor = writable(false);
export const similarKeys = writable([]); // 내 취향: 고른 팀과 비슷한 팀 키(비슷한 팀 파일에서)
export const artistSimilarKeys = writable([]); // 아티스트 화면: 이 팀과 비슷한 팀 키(점수 순)
