/**
 * 차트 #/charts/<종류>[/<장르·도시>] (정보 구조 v2 묶음 F) — 늘 같은 기준으로 매긴 순위표.
 * 전체 · 장르별 · 도시별 · 떠오르는 팀 · 갓 데뷔(갓 데뷔는 candidates.js 의 갓 데뷔 화면이 이 머리를 씀).
 * 차트는 내 필터·가중치와 상관없이 기본 기준으로 계산하고, 지난주(기준일 − 7일) 같은 기준 순위와 비교해 ▲▼.
 * 조건을 바꾸고 싶으면 '이 조건을 발굴에서 바꿔 보기'. 화면 조각은 chart_parts.js (2026-11-29 정리).
 */
import { appState, cloneDefaults } from '../state.js';
import {
  buildParams, ensureTeamCitiesLoaded, fillTemplate, getSqlTemplate, queryDiscoveryStages,
  queryRisingPreset, runRawSql,
} from '../db.js';
import { loadCityProfiles, loadVenueLadder } from '../db_venue.js';
import { isoMinusDays } from '../components/team_metrics.js';
import { escapeHtml, fmtInt, naCell, plainWhyLine } from '../ui.js';
import { attachTeamPeek, peekKeyFromHash } from '../components/team_peek.js';
import { collapseRows } from '../list_more.js';
import { rankWhyLines } from '../why_rank.js';
import { CHART_SIZE, chartHeadHtml, chartRowHtml, renderChartTabsHtml as chartHead, TAB_LABELS } from '../chart_parts.js';

const POOL = 300; // 도시 차트는 전체 상위 300 안에서 고른다
const WEEK = 7;

/** 갓 데뷔 화면(candidates.js)도 같은 머리를 씀 */
export function renderChartTabsHtml(kind, param = '', pickerHtml = '') {
  return chartHead(kind, param, { pickerHtml, discoverHref: discoverHref(kind, param) });
}

async function candidateChart(asOf, genre = '') {
  const tpl = await getSqlTemplate('candidates');
  if (!tpl) return [];
  const cfg = { ...cloneDefaults(), as_of: asOf, limit: POOL };
  const res = await runRawSql(fillTemplate(tpl, buildParams({ as_of: asOf, genre, limit: POOL }, cfg)));
  return res.rows;
}

async function chartRows(kind, param, asOf) {
  if (kind === 'rising') return queryRisingPreset({ as_of: asOf });
  if (kind === 'genre') return candidateChart(asOf, param);
  const rows = await candidateChart(asOf);
  if (kind === 'city') return rows.filter(r => appState.teamCitiesByTeam.get(r.team_key)?.home_city === param);
  return rows;
}

function pickerHtml(kind, param, cities) {
  if (kind === 'genre') {
    const genres = appState.validGenres.filter(g => g && g !== '미분류');
    return `<label class="chart-picker">장르 <select class="select" data-chart-pick="genre">${genres.map(g => `<option value="${escapeHtml(g)}"${g === param ? ' selected' : ''}>${escapeHtml(g)}</option>`).join('')}</select></label>`;
  }
  if (kind === 'city') {
    return `<label class="chart-picker">도시 <select class="select" data-chart-pick="city">${cities.map(c => `<option value="${escapeHtml(c)}"${c === param ? ' selected' : ''}>${escapeHtml(c)}</option>`).join('')}</select></label>`;
  }
  return '';
}

function discoverHref(kind, param) {
  if (kind === 'genre' && param) return `#/discover?genre=${encodeURIComponent(param)}`;
  if (kind === 'city' && param) return `#/discover?hcity=${encodeURIComponent(param)}`;
  if (kind === 'rising') return '#/discover?preset=rising';
  if (kind === 'debut') return '#/discover?rm=12';
  return '#/discover';
}

/** 주목 이유 — 점수 차트는 발굴과 같이 이 목록에서 드문 이유가 앞(why_rank.js), 떠오르는 차트는 언급 종류 수 */
function whyByTeam(kind, rows, asOf, ladder) {
  // 떠오르는 차트는 그 차트의 기준(언급이 얼마나 늘었나)이 곧 이유 — 숫자 칸 두 개 대신 이 한 줄 (휴대폰에도 보임)
  if (kind === 'rising') return new Map(rows.map(r => [r.team_key, `언급 ${fmtInt(r.prev_n)}건 → ${fmtInt(r.recent_n)}건 (최근 30일) · ${fmtInt(r.recent_branches)}종류에서 언급`]));
  const withFacts = rows.map(r => ({
    ...r,
    first_release: appState.firstReleaseByTeam?.get(r.team_key) || r.first_release || '',
    home_city: appState.teamCitiesByTeam.get(r.team_key)?.home_city || '',
  }));
  const ranked = rankWhyLines(withFacts, { asOf, ladderTeams: ladder?.teams });
  return new Map(rows.map(r => [r.team_key, ranked.get(r.team_key) || plainWhyLine(r)]));
}

/** @param {HTMLElement} root */
export async function renderChartsView(root) {
  const kind = ['all', 'genre', 'city', 'rising'].includes(appState.chartKind) ? appState.chartKind : 'all';
  const initialPeek = peekKeyFromHash();
  const asOf = appState.dataEnd || appState.cfg.as_of || '2026-11-28';
  const prevAsOf = isoMinusDays(asOf, WEEK);
  const [cp] = await Promise.all([loadCityProfiles(), ensureTeamCitiesLoaded().catch(() => null)]);
  const cities = cp?.cities
    ? Object.entries(cp.cities).sort((a, b) => (b[1].nights || 0) - (a[1].nights || 0)).map(([n]) => n)
    : [...new Set([...appState.teamCitiesByTeam.values()].map(v => v.home_city).filter(Boolean))];
  let param = appState.chartParam || '';
  if (kind === 'genre' && !param) param = appState.validGenres.find(g => g && g !== '미분류') || '';
  if (kind === 'city' && !param) param = cities[0] || '서울';

  const [rows, prevRows, stageData, ladder] = await Promise.all([
    chartRows(kind, param, asOf),
    chartRows(kind, param, prevAsOf).catch(() => []),
    queryDiscoveryStages({ as_of: asOf }).catch(() => null),
    kind === 'rising' ? Promise.resolve(null) : loadVenueLadder().catch(() => null),
  ]);
  const top = rows.slice(0, CHART_SIZE);
  const prevPos = new Map(prevRows.slice(0, CHART_SIZE).map((r, i) => [r.team_key, i + 1]));
  const stageByTeam = new Map((stageData?.rows || []).map(r => [r.team_key, r.stage]));
  const whyMap = whyByTeam(kind, top, asOf, ladder);
  const shownParam = kind === 'genre' || kind === 'city' ? param : '';
  const emptyMsg = kind === 'city' && !appState.teamCitiesByTeam.size ? '팀별 활동 도시 자료가 아직 없어요' : '이 기준에 맞는 팀이 없어요';

  root.innerHTML = `
    ${renderChartTabsHtml(kind, shownParam, pickerHtml(kind, param, cities))}
    <p class="small muted chart-meta">기준 ${escapeHtml(asOf)} · 상위 ${fmtInt(CHART_SIZE)}팀 · ▲▼는 지난주(${escapeHtml(prevAsOf || '')})보다 오르내린 순위예요</p>
    <section class="block chart-block">
      ${top.length ? `
        <div class="table-wrap">
          <table class="data-table chart-table" aria-label="${escapeHtml(TAB_LABELS[kind])} 차트">
            <thead>${chartHeadHtml()}</thead>
            <tbody>${top.map((r, i) => chartRowHtml(r, i, { prevPos: prevPos.get(r.team_key), stage: stageByTeam.get(r.team_key), why: whyMap.get(r.team_key) })).join('')}</tbody>
          </table>
        </div>` : `<div class="chart-empty">${naCell(emptyMsg, { block: true })}</div>`}
    </section>
    <p class="small muted place-evidence">점수가 실제로 얼마나 맞았는지는 <a href="#/verify/backtest">검증 › 점수 신뢰도</a>에서 볼 수 있어요</p>`;

  collapseRows(root.querySelector('.chart-table tbody'));   // 처음 20줄 + '더 보기' (docs/ux_simplify_2026-11-28.md ⑧)
  // 줄을 누르거나 Enter → 오른쪽 미리보기(팀 이름 링크는 그대로 팀 페이지로)
  const openPeek = attachTeamPeek(root, { initialKey: initialPeek });
  const tbody = root.querySelector('.chart-table tbody');
  tbody?.addEventListener('click', (e) => {
    if (e.target.closest('a, button, .cd-infotip')) return;
    const tr = e.target.closest('tr[data-team-key]');
    if (tr) openPeek(tr.dataset.teamKey);
  });
  tbody?.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || !e.target.matches('tr[data-team-key]')) return;
    e.preventDefault();
    openPeek(e.target.dataset.teamKey);
  });

  root.querySelector('[data-chart-pick]')?.addEventListener('change', (e) => {
    const v = e.target.value;
    window.location.hash = `#/charts/${kind}/${encodeURIComponent(v)}`;
  });
}
