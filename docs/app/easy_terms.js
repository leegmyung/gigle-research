/**
 * 쉬운 말 바꾸기 (docs/ux_simplify_2026-11-28.md ⑥) — 자료 파일(alerts.json 등)에서 오는 글자에 남은 안쪽 용어를 화면에서 바꾼다.
 * 자료 파일은 매일 21시 스크립트가 새로 만들기 때문에, 앱이 읽을 때 한 번 바꾼다(자료 값·종류 코드는 그대로).
 * 순수 함수 (tests/js/ux_terms.test.mjs).
 */

// 긴 말부터 바꾼다(짧은 말이 먼저 바뀌어 긴 말을 깨뜨리지 않게)
const REPLACEMENTS = [
  [/선정·중간 정답/g, '선정·수상 후보'],
  [/여러 갈래/g, '여러 곳에서 보임'],
  [/(\d+)개 갈래/g, '신호 $1종류'],
  [/백지 신인/g, '언급 전 신인'],
  [/백지/g, '언급 전'],
  [/맥락 매(체|거진)/g, '큰 매거진'],
  [/발굴 매(체|거진)/g, '신인 소개 매체'],
  [/같은 집안/g, '같은 주최'],
  [/센 정답/g, '수상·선정'],
  [/정답/g, '수상·선정'],
  [/갈래/g, '신호 종류'],
  [/체급/g, '공연장 크기'],
  // 등급·크기 옛 표기 (docs/terms_audit_2026-11-29.md) — 자료 파일 글(알림·사건)의 '(L급)'·'S등급'
  [/\bXL급/g, '초대형'],
  [/\bL급/g, '대형'],
  [/\bM급/g, '중형'],
  [/\bS급/g, '소형'],
  [/S·A등급/g, '최상위·주요 상'],
  [/S등급/g, '최상위 상'],
  [/A등급/g, '주요 상'],
  [/B등급/g, '일반 상'],
];

/** @param {unknown} text @returns {string} */
export function easyText(text) {
  if (text === null || text === undefined) return '';
  let s = String(text);
  for (const [re, to] of REPLACEMENTS) s = s.replace(re, to);
  return s;
}

// 검수 웹 확인 글(config/review_web_checks.json note)에 섞인 안쪽 파일·칸 이름 → 쉬운 말 (2026-12-01, 자료는 그대로)
const WEB_NOTE_TERMS = [
  [/(?:config\/)?debut_overrides(?:\.json)?\s*에/g, '데뷔 보정표에'],
  [/(?:config\/)?debut_overrides(?:\.json)?/g, '데뷔 보정표'],
  [/(?:config\/)?genre_overrides(?:\.json)?\s*에/g, '장르 보정표에'],
  [/(?:config\/)?genre_overrides(?:\.json)?/g, '장르 보정표'],
  [/(?:config\/)?artist_aliases(?:\.json)?\s+distinct/g, '같은 팀 이름표에 "다른 팀"으로'],
  [/(?:config\/)?artist_aliases(?:\.json)?\s*에/g, '같은 팀 이름표에'],
  [/(?:config\/)?artist_aliases(?:\.json)?/g, '같은 팀 이름표'],
  [/(?:config\/)?venue_aliases(?:\.json)?/g, '공연장 이름표'],
  [/(?:config\/)?link_blocklist(?:\.json)?/g, '잘못 붙은 링크 목록'],
  [/(?:config\/)?record_splits(?:\.json)?/g, '기록 나눔표'],
  [/\bplatform_ids\b/g, '플랫폼 번호'],
  [/\bvenue_capacity\b/g, '수용 인원'],
  [/\bvenue_type\b/g, '공연장 종류'],
  [/\bconfig\/[a-z_]+\.json\s*에/g, '보정표에'],
  [/\bconfig\/[a-z_]+\.json/g, '보정표'],
];
// '장르 hiphop' 처럼 장르 칸 코드가 글에 그대로 나온 것만 (계정 이름 속 영어는 건드리지 않음)
const GENRE_CODE_WORDS = { hiphop: '힙합', rock: '록', metal: '메탈', electronic: '일렉트로닉', folk: '포크', rnb: 'R&B', jazz: '재즈', ballad: '발라드' };

/** @param {unknown} text @returns {string} */
export function easyWebNote(text) {
  if (text === null || text === undefined) return '';
  let s = String(text);
  for (const [re, to] of WEB_NOTE_TERMS) s = s.replace(re, to);
  return s.replace(/(장르(?: 보정표)?)\s+(hiphop|rock|metal|electronic|folk|rnb|jazz|ballad)\b/g, (_, head, code) => `${head} ${GENRE_CODE_WORDS[code]}`);
}

/** 알림 종류 코드 → 쉬운 이름 (앱 이름이 자료 파일 이름보다 먼저) */
export const EASY_ALERT_TYPE_LABELS = Object.freeze({
  new_outcome: '새 수상·선정',
  new_selection: '새 선정·지원',
  blank_first_mention: '언급 전 신인 첫 언급',
  stage_up: '단계 상승',
  big_venue_first: '큰 공연장 첫 출연',
  festival_first: '큰 페스티벌 첫 출연',
  peer_winner: '같은 무대 수상 팀',
  rank_jump: '순위 급상승',
  spike: '언급 급증',
  new_gig: '새 공연',
  past_outcome: '과거 수상·선정 기록 추가',
  past_festival_first: '과거 큰 페스티벌 기록 추가',
});

/**
 * @param {string} type
 * @param {Record<string,string>} [dataTypes] alerts.json 의 types
 */
export function easyAlertTypeLabel(type, dataTypes = {}) {
  const t = String(type || '');
  return EASY_ALERT_TYPE_LABELS[t] || easyText(dataTypes?.[t] || t);
}

/** 자료 파일의 notes(블록 설명 글) 묶음 → 값마다 쉬운 말 (venue_profiles.json·city_profiles.json 의 notes) */
export function easyNotes(notes) {
  if (!notes || typeof notes !== 'object') return {};
  return Object.fromEntries(Object.entries(notes).map(([k, v]) => [k, easyText(v)]));
}

/**
 * 사건 기록(event_stars.csv) 글 → 쉬운 말 + 글 속 출처 코드(instagram·overtone 등)를 출처 이름으로 (2026-11-29).
 * @param {unknown} text
 * @param {Record<string,string>} [sourceLabels] ui.js SOURCE_LABELS
 */
export function easyEventText(text, sourceLabels = {}) {
  return easyText(text)
    .replace(/\b[a-z][a-z_]+\b/g, w => sourceLabels[w] || w)
    .replace(/\(([SAB])\)/g, (m, g) => `(${OUTCOME_GRADE[g].label})`);   // 'CJ 튠업 (S)' — 수상·선정 등급 코드
}


/**
 * 공연장 크기 — 앱 전체에서 이 한 가지 말만 (2026-11-29 용어 통일, docs/terms_audit_2026-11-29.md).
 * 데이터 코드(S·M·L·XL)는 그대로 두고 화면 글자만 이 표에서. 숫자(수용 인원)는 말풍선·설명에.
 */
export const VENUE_SIZE = Object.freeze({
  S: { label: '소형', range: '150명 이하', tip: '수용 150명 이하' },
  M: { label: '중형', range: '151~400명', tip: '수용 151~400명' },
  L: { label: '대형', range: '401~1,000명', tip: '수용 401~1,000명' },
  XL: { label: '초대형', range: '1,001명 이상', tip: '수용 1,001명 이상' },
});
const sizeOf = code => VENUE_SIZE[String(code || '').trim().toUpperCase()] || null;

/** '소형' (모르면 '크기 모름') */
export function venueSizeLabel(code) {
  return sizeOf(code)?.label || '크기 모름';
}
/** 말풍선 — '소형 공연장 — 수용 150명 이하' */
export function venueSizeTip(code) {
  const s = sizeOf(code);
  return s ? `${s.label} 공연장 — ${s.tip}` : '공연장 크기 자료 없음';
}
/** 사다리·범례처럼 범위를 같이 보여 줄 때 — '중형 (151~400명)' */
export function venueSizeLong(code) {
  const s = sizeOf(code);
  return s ? `${s.label} (${s.range})` : '크기 모름';
}
/** 거르기 — '소형만' · '중형 이하' */
export function venueSizeUpTo(code) {
  const s = sizeOf(code);
  if (!s) return '';
  return String(code).toUpperCase() === 'S' ? `${s.label}만` : `${s.label} 이하`;
}

/**
 * 수상·선정 등급 — 화면은 말로, 검증 화면만 코드(S·A·B)를 같이 (config/source_roles.json outcomes 의 grade).
 */
export const OUTCOME_GRADE = Object.freeze({
  S: { label: '최상위 상', tip: '전국 단위 최종 수상·선정 (예: 한대음 올해의 신인 · 올해의 헬로루키 · CJ 튠업) — 가중치 3' },
  A: { label: '주요 상', tip: '주요 신인 프로그램 결선·최종 (예: 펜타포트 슈퍼루키 · 뮤즈온 · 인디스땅스) — 가중치 2' },
  B: { label: '일반 상', tip: '단계가 낮거나 기성 팀이 섞인 수상·선정 (예: 한대음 장르 부문 · 부산록페 본무대) — 가중치 1' },
});

/** '최상위 상' · withCode → '최상위 상 (S)' (검증 화면) · 모르는 코드는 '' */
export function gradeLabel(code, { withCode = false } = {}) {
  const k = String(code || '').trim().toUpperCase();
  const g = OUTCOME_GRADE[k];
  if (!g) return '';
  return withCode ? `${g.label} (${k})` : g.label;
}
