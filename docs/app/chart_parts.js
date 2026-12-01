/**
 * 차트 #/charts 화면 조각 (2026-11-29 차트 정리 — 발굴 탭과 같은 결).
 * - 종류 고르기는 한 줄: 전체 · 장르별 · 도시별 · 떠오르는 · 갓 데뷔 + (장르·도시를 고르는 칸이 같은 줄 오른쪽)
 * - 차트마다 '무슨 뜻인지' 한 줄(해요체) — 긴 정의는 ⓘ 안으로
 * - 팀 이름 = 팀 페이지 링크(발굴과 같은 candTeamCellHtml), 줄 안 사진·▶ 단추 없음
 * - 색: 강조색(주황)은 지금 고른 종류 하나에만. 오름 ▲·새로 = 초록, 내림 ▼ = 빨강(발굴 순위 변동과 같은 색)
 * 쓰는 곳: views/charts.js(차트), views/candidates.js(갓 데뷔 화면 머리) · 시험: tests/js/chart_parts.test.mjs
 */
import { candTeamCellHtml } from './cand_row.js';
import { escapeHtml, fmtInt, fmtNum, genreConfidenceBadgeHtml, INFO_TIPS, infoTip, stageBadgeHtml } from './ui.js';
import { compareToggleHtml } from './components/compare_tray.js';

export const CHART_SIZE = 50;

export const TAB_LABELS = { all: '전체', genre: '장르별', city: '도시별', rising: '떠오르는', debut: '갓 데뷔' };

/** 차트마다 '무슨 뜻인지' 한 줄. {p} = 고른 장르·도시 */
const MEANING = {
  all: '신인 후보 점수가 높은 순서예요. 최근 3년 공연·매거진·선정 기록이 여러 곳에서 보일수록 높아요.',
  genre: "'전체'와 같은 점수로, 대표 장르가 {p}인 팀만 모았어요.",
  city: "'전체' 상위 300팀 중 공연을 가장 많이 한 도시가 {p}인 팀이에요.",
  rising: '최근 30일 언급이 그 전 30일보다 늘어난 팀을, 늘어난 만큼 순서로 모았어요.',
  debut: '최근 12개월 안에 첫 발매한 신인만 따로 매긴 순위예요.',
};

/** ⓘ 안에 넣는 자세한 정의 (예전 '이 차트의 정의' 상자 글) */
const DETAIL = {
  all: { what: '신인 후보 점수 순위예요. 기준일 전 3년 기록, 신인 3년 이내, 유명 팀과 이미 수상·선정된 팀은 빼요. 공연장 수만 최근 2년이에요.', period: '기준일 전 3년(공연장 수는 2년)', compare: '내 조건과 상관없이 늘 같은 기준 — 바꾸려면 팀 목록에서' },
  genre: { what: "'전체'와 같은 점수로 대표 장르가 이 장르인 팀만 모아요. 장르를 기록에서 짐작한 팀은 이름 옆에 '추정'이 붙어요.", period: '기준일 전 3년', compare: '같은 장르 팀끼리' },
  city: { what: "'전체' 상위 300팀 중 활동 도시(공연한 날이 가장 많은 도시)가 이 도시인 팀이에요.", period: '최근 2년 공연 도시', compare: '같은 도시 팀끼리' },
  rising: { what: '유명 팀은 빼고, 가장 큰 무대가 중형 이하이고 멜론 팬 1만 이하인 팀 중에서 최근 30일 다른 곳(공연장·매체·선정)의 언급이 그 전 30일보다 많은 팀이에요. 늘어난 만큼 순서예요.', period: '최근 30일 vs 그 전 30일', compare: '조건에 맞는 팀끼리' },
  debut: { what: '기준일 전 12개월 안에 첫 발매했고, 그 전에는 기록이 없던 신인만 따로 매긴 순위예요.', period: '기준일 전 12개월', compare: '갓 데뷔 팀끼리' },
};

/** @returns {string} 차트 뜻 한 줄 (해요체) */
export function chartMeaning(kind, param = '') {
  const line = MEANING[kind] || MEANING.all;
  return line.replace('{p}', param || '이 장르');
}

/**
 * 차트 머리: 제목 · 발굴로 가는 단추 · 종류 고르기 한 줄(+장르·도시 칸) · 뜻 한 줄(ⓘ에 자세한 정의).
 * @param {string} kind
 * @param {string} [param] 고른 장르·도시
 * @param {{pickerHtml?:string, discoverHref?:string}} [o]
 */
export function renderChartTabsHtml(kind, param = '', o = {}) {
  const href = k => (k === 'all' ? '#/charts' : `#/charts/${k}`);
  const tabs = Object.keys(TAB_LABELS).map(k => `<a class="chart-tab${k === kind ? ' is-active' : ''}" href="${href(k)}"${k === kind ? ' aria-current="page"' : ''}>${TAB_LABELS[k]}</a>`).join('');
  return `
    <div class="chart-head">
      <div class="chart-head-top">
        <h1 class="discover-title">차트</h1>
        <a class="btn btn-sm chart-to-discover" href="${escapeHtml(o.discoverHref || '#/teams')}">이 조건을 팀 목록에서 바꿔 보기 →</a>
      </div>
      <p class="small muted chart-role">늘 같은 기준으로 매긴 순위표예요 · 매주 지난주와 비교해요</p>
      <div class="chart-kind-row">
        <nav class="chart-tabs" aria-label="차트 종류">${tabs}</nav>
        ${o.pickerHtml || ''}
      </div>
      <p class="chart-def">${escapeHtml(chartMeaning(kind, param))}${infoTip(`${TAB_LABELS[kind] || '전체'} 차트 기준`, DETAIL[kind] || DETAIL.all, { compact: true })}</p>
    </div>`;
}

/** 지난주 대비 — 발굴 순위 변동과 같은 꼬리표·색 (▲·새로 초록, ▼ 빨강, 같음 옅은 –) */
export function chartDeltaHtml(cur, prevPos) {
  if (prevPos === undefined) return '<span class="rank-delta is-up" title="지난주 이 차트에 없던 팀">새로</span>';
  const d = prevPos - cur;
  if (d > 0) return `<span class="rank-delta is-up" title="지난주 ${prevPos}위">▲${fmtInt(d)}</span>`;
  if (d < 0) return `<span class="rank-delta is-down" title="지난주 ${prevPos}위">▼${fmtInt(-d)}</span>`;
  return '<span class="rank-delta is-flat" title="지난주와 같은 순위">–</span>';
}

/**
 * 차트 한 줄 — 모든 차트가 같은 칸(떠오르는 차트의 언급 수는 주목 이유 줄에, charts.js whyByTeam).
 * @param {object} r 차트 줄
 * @param {number} i 0부터
 * @param {{prevPos?:number, stage?:number, why?:string}} o
 */
export function chartRowHtml(r, i, o) {
  const name = r.display_name || r.team_key;
  const delta = chartDeltaHtml(i + 1, o.prevPos);
  // 발굴 단계 꼬리표는 발굴 표처럼 이름 아래 장르 앞에 (따로 있던 '단계' 칸은 없앰)
  const stage = o.stage !== undefined && o.stage !== null ? stageBadgeHtml(o.stage, { short: true }) : '';
  const genre = r.primary_genre ? `<span>${escapeHtml(r.primary_genre)}</span>${genreConfidenceBadgeHtml(r.team_key)}` : '';
  const sub = stage || genre ? `<div class="row-team-sub small muted">${stage}${genre}</div>` : '';
  const score = r.score !== null && r.score !== undefined ? fmtNum(Number(r.score), 2) : '—';
  const why = o.why || '';
  return `
    <tr class="clickable" tabindex="0" data-team-key="${escapeHtml(r.team_key)}">
      <td class="num col-fit chart-rank"><strong>${i + 1}</strong></td>
      <td class="col-fit center chart-delta-col">${delta}</td>
      <td class="chart-team-col">${candTeamCellHtml(r, { idx: i, subRowHtml: sub, whyTxt: why, rankDeltaHtml: delta })}</td>
      <td class="num chart-score-col">${score}</td>
      <td class="chart-why col-clip" title="${escapeHtml(why)}">${escapeHtml(why)}</td>
      <td class="col-fit chart-act-col">${compareToggleHtml(r.team_key, name, { variant: 'icon' })}</td>
    </tr>`;
}

/** 표 머리 — 줄(chartRowHtml)과 칸 순서가 같아야 함 */
export function chartHeadHtml() {
  return `<tr><th class="num col-fit">#</th><th class="col-fit center chart-delta-col">지난주</th><th class="chart-team-col">팀${infoTip('발굴 단계 (이름 아래 꼬리표)', INFO_TIPS.discovery_stage, { compact: true })}</th>`
    + `<th class="num chart-score-col">점수${infoTip('종합 점수', INFO_TIPS.score, { compact: true })}</th>`
    + `<th class="col-clip">주목 이유</th><th class="col-fit chart-act-col"><span class="sr-visually-hidden">비교</span></th></tr>`;
}
