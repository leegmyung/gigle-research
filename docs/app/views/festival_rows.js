/**
 * 페스티벌 회차표 한 줄·종류 꼬리표·비율 글자 — 목록(festivals.js)과 페스티벌 페이지(festival_page.js)가 같이 씀.
 * 브라우저 전용 모듈(DuckDB)을 불러오지 않아 node 테스트로 검사한다 (tests/js/festival_rows.test.mjs).
 */
import { escapeHtml, fmtInt, gradeBadgeHtml, naCell } from '../ui.js';

export function pctText(v) {
  return v === null || v === undefined ? '—' : `${Math.round(Number(v) * 100)}%`;
}

/** 페스티벌 종류 꼬리표: 정답 표(수상·선정) · 공식 라인업 표(config/festival_lineups.json) · 신호 */
export function festivalKindLabel(kind) {
  if (kind === 'outcome') return '수상·선정 프로그램';
  if (kind === 'lineup') return '공식 라인업';
  return '신호(라인업)';
}

/** 회차 날짜·장소·근거 칸 (라인업 표가 있는 회차 — festival_profiles.json 의 days·venue·source_url) */
function _whenWhereHtml(e) {
  const when = _dayRange(Array.isArray(e.days) && e.days.length ? e.days : (e.date ? [e.date] : []));
  const venue = String(e.venue || '').replace(/\s*\([^)]*\)\s*$/, '');   // 괄호 속 주소는 줄여서
  const src = e.source_url
    ? ` <a class="small" href="${escapeHtml(e.source_url)}" target="_blank" rel="noopener noreferrer" title="라인업 근거(공식 포스터·기사)">근거</a>`
    : '';
  return `<span class="mono">${escapeHtml(when || '—')}</span>${venue ? ` <span class="small muted">${escapeHtml(venue)}</span>` : ''}${src}`;
}

/** 회차표 한 줄: 회차 · 날짜·장소(근거 글) · 라인업(국내 팀, 공식 전체 수) · 새 팀 · 첫 페스티벌 · 그 뒤 정답 */
export function editionRowHtml(year, e) {
  const winners = Array.isArray(e.later_winners) ? e.later_winners : [];
  const names = winners.slice(0, 4).map(w => `<a href="#/team/${encodeURIComponent(w.team_key)}">${escapeHtml(w.name)}</a> ${gradeBadgeHtml(w.grade)}`).join(' · ');
  return `
    <tr>
      <td class="mono col-fit" data-label="회차">${escapeHtml(year)}${e.upcoming ? ' <span class="venue-upcoming-pill">예정</span>' : ''}</td>
      <td data-label="날짜·장소">${_whenWhereHtml(e)}</td>
      <td class="num" data-label="라인업">${fmtInt(e.lineup)}팀${e.official_lineup ? ` <span class="small muted num-suffix is-wide" title="공식 라인업 전체(해외 팀 포함) — 라인업 칸은 그중 국내 팀">/ 공식 ${fmtInt(e.official_lineup)}</span>` : ' <span class="num-suffix is-wide" aria-hidden="true"></span>'}</td>
      <td class="num" data-label="새 팀">${pctText(e.new_to_festival_share)}</td>
      <td class="num" data-label="첫 페스티벌">${pctText(e.first_festival_share)}</td>
      <td data-label="그 뒤 수상·선정">${e.upcoming ? naCell('아직 열리지 않은 회차라 세지 않아요', { label: '—' }) : `<span><strong>${fmtInt(e.later_winners_total || 0)}팀</strong>${names ? ` <span class="small">${names}</span>` : ''}${winners.length > 4 ? ` <span class="small muted">외 ${fmtInt(winners.length - 4)}</span>` : ''}</span>`}</td>
    </tr>`;
}

function _dayRange(dates) {
  if (!Array.isArray(dates) || !dates.length) return '';
  const md = d => String(d).slice(5).replace('-', '/');
  return dates.length > 1 ? `${md(dates[0])}~${md(dates[dates.length - 1])}` : md(dates[0]);
}

/**
 * 날짜·장소만 있는 페스티벌 표 (페스티벌라이프 목록 — 라인업은 포스터 그림이라 팀이 없음).
 * 줄 = 페스티벌 · 회차 연도(누르면 근거 글) · 최근 회차 날짜 · 장소. 라인업 페스티벌과 연결되면 이름이 그 페이지로.
 * @param {{name: string, festival: string|null, editions: Object<string, {dates: string[], venue: string, url: string}>}[]} rows
 */
export function catalogTableHtml(rows) {
  if (!Array.isArray(rows) || !rows.length) return '';
  const body = rows.map((r) => {
    const eds = Object.entries(r.editions || {}).sort((a, b) => a[0].localeCompare(b[0]));
    const [lastYear, last] = eds[eds.length - 1] || ['', {}];
    const name = r.festival
      ? `<a href="#/festival/${encodeURIComponent(r.festival)}"><strong>${escapeHtml(r.name)}</strong></a>`
      : `<strong>${escapeHtml(r.name)}</strong>`;
    const years = eds.map(([y, e]) => (e.url
      ? `<a class="fest-cat-year" href="${escapeHtml(e.url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(_dayRange(e.dates) || y)} · 근거 글(페스티벌라이프)">${escapeHtml(y)}</a>`
      : escapeHtml(y))).join(' ');
    return `
    <tr>
      <td class="col-name" data-label="페스티벌">${name}</td>
      <td data-label="회차">${years}</td>
      <td class="mono col-fit" data-label="최근 날짜">${escapeHtml(lastYear)} ${escapeHtml(_dayRange(last.dates))}</td>
      <td data-label="장소">${escapeHtml(last.venue || '—')}</td>
    </tr>`;
  }).join('');
  return `
    <div class="table-wrap">
      <table class="data-table stack-table fest-catalog-table">
        <thead><tr><th>페스티벌</th><th>회차 (누르면 근거 글)</th><th class="col-fit">최근 날짜</th><th>장소</th></tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>`;
}

// ---------- 목록 화면: 다가오는 페스티벌 · 라인업 페스티벌 회차 표 · 날짜·장소만 줄 (2026-11-29) ----------

const DAY_MS = 86400000;
function _addDays(iso, n) {
  return new Date(Date.parse(`${iso}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);
}
function _span(dates) {
  const ds = (Array.isArray(dates) ? dates : []).map(String).filter(d => /^\d{4}-\d{2}-\d{2}/.test(d)).sort();
  return ds.length ? [ds[0].slice(0, 10), ds[ds.length - 1].slice(0, 10)] : null;
}

/**
 * 다가오는 페스티벌: 기준일부터 days 일 안에 열리는 회차 — 라인업 표가 있는 회차(팀 목록 포함)를 먼저 보고,
 * 페스티벌라이프 목록에만 있는 회차는 라인업 없이. 같은 페스티벌·같은 해는 한 줄. 첫날 순.
 * @returns {{name: string, festival: string|null, year: string, dates: string[], venue: string, url: string, teams: object[]}[]}
 */
export function upcomingItems(fp, asOf, days = 90) {
  return festivalItemsInRange(fp, asOf, _addDays(asOf, days));
}

/**
 * from~to(양 끝 포함)에 하루라도 걸치는 페스티벌 회차 — 다가오는 페스티벌(위)과 공연 일정 화면(gigs.js, 지난 공연 포함)이 같이 씀.
 * 라인업 표 회차를 먼저, 페스티벌라이프 목록에만 있는 회차는 라인업 없이. 같은 페스티벌·같은 해는 한 줄. 첫날 순.
 * @returns {{name: string, festival: string|null, year: string, dates: string[], venue: string, url: string, teams: object[], start: string}[]}
 */
export function festivalItemsInRange(fp, from, to) {
  const inWindow = sp => sp && sp[1] >= from && sp[0] <= to;
  const out = [];
  const seen = new Set();
  for (const [key, f] of Object.entries(fp?.festivals || {})) {
    for (const [year, e] of Object.entries(f.editions || {})) {
      const dates = Array.isArray(e.days) && e.days.length ? e.days : (e.date ? [e.date] : []);
      const sp = _span(dates);
      if (!inWindow(sp)) continue;
      seen.add(`${key}|${year}`);
      out.push({ name: f.label || key, festival: key, year, dates, venue: String(e.venue || ''), url: String(e.source_url || ''),
        teams: Array.isArray(e.teams) ? e.teams : [], start: sp[0] });
    }
  }
  for (const r of Array.isArray(fp?.catalog) ? fp.catalog : []) {
    for (const [year, e] of Object.entries(r.editions || {})) {
      const sp = _span(e.dates);
      if (!inWindow(sp) || (r.festival && seen.has(`${r.festival}|${year}`))) continue;
      const label = r.festival ? (fp.festivals?.[r.festival]?.label || r.name) : r.name;
      out.push({ name: label, festival: r.festival || null, year, dates: e.dates, venue: String(e.venue || ''), url: String(e.url || ''),
        teams: [], start: sp[0] });
    }
  }
  return out.sort((a, b) => a.start.localeCompare(b.start) || a.name.localeCompare(b.name));
}

/**
 * 다가오는 페스티벌 표 — 줄 = 날짜 · 페스티벌 · 장소 · 라인업 속 우리 후보(지금 후보 순위 순, 이름은 후보만).
 * @param {ReturnType<typeof upcomingItems>} items
 * @param {Map<string, {score: number, rank: number}>} candByKey 지금 후보(상위 300) — 팀 키 → 점수·순위
 */
export function upcomingHtml(items, candByKey = new Map()) {
  if (!Array.isArray(items) || !items.length) return '';
  const body = items.map((it) => {
    const name = it.festival
      ? `<a href="#/festival/${encodeURIComponent(it.festival)}"><strong>${escapeHtml(it.name)}</strong></a>`
      : `<strong>${escapeHtml(it.name)}</strong>`;
    const src = it.url ? ` <a class="small" href="${escapeHtml(it.url)}" target="_blank" rel="noopener noreferrer" title="근거 글(페스티벌라이프)">근거</a>` : '';
    let cands;
    if (!it.teams.length) {
      cands = '<span class="small muted">라인업 아직 없음 — 포스터가 나오면 채워요</span>';
    } else {
      const hits = it.teams.map(t => ({ ...t, c: candByKey.get(t.team_key) })).filter(t => t.c).sort((a, b) => a.c.rank - b.c.rank);
      const shown = hits.slice(0, 6).map(t => `<a href="#/team/${encodeURIComponent(t.team_key)}">${escapeHtml(t.name || t.team_key)}</a> <span class="small muted">#${fmtInt(t.c.rank)}</span>`).join(' · ');
      cands = `<span><strong>후보 ${fmtInt(hits.length)}팀</strong> <span class="small muted">/ 라인업 국내 ${fmtInt(it.teams.length)}팀</span>${shown ? ` <span class="small">— ${shown}${hits.length > 6 ? ` 외 ${fmtInt(hits.length - 6)}` : ''}</span>` : ''}</span>`;
    }
    return `
    <tr>
      <td class="mono col-fit" data-label="날짜">${escapeHtml(_dayRange(it.dates))}</td>
      <td class="col-name" data-label="페스티벌">${name}${src}</td>
      <td data-label="장소">${escapeHtml(String(it.venue || '—').replace(/\s*\([^)]*\)\s*$/, ''))}</td>
      <td data-label="라인업 속 우리 후보">${cands}</td>
    </tr>`;
  }).join('');
  return `
    <div class="table-wrap">
      <table class="data-table stack-table fest-upcoming-table">
        <thead><tr><th class="col-fit">날짜</th><th>페스티벌</th><th>장소</th><th>라인업 속 우리 후보 (후보 순위 순)</th></tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>`;
}

/**
 * 라인업 있는 페스티벌 회차 표 — 줄 = 페스티벌(누적 팀 많은 순), 칸 = 연도마다 '국내 N / 공식 M'(공식 = 해외 포함 전체).
 * @param {Object<string, object>} festivals festival_profiles.json festivals
 */
export function editionMatrixHtml(festivals) {
  const entries = Object.entries(festivals || {}).sort((a, b) => (b[1].teams_total || 0) - (a[1].teams_total || 0)
    || String(a[1].label || a[0]).localeCompare(String(b[1].label || b[0])));
  if (!entries.length) return '';
  const years = [...new Set(entries.flatMap(([, f]) => Object.keys(f.editions || {})))].sort();
  const cell = (e) => {
    if (!e) return '<td class="num" data-label=""><span class="muted">—</span></td>';
    const off = e.official_lineup ? ` <span class="small muted">/ ${fmtInt(e.official_lineup)}</span>` : '';
    return `<td class="num">${fmtInt(e.lineup || 0)}${off}${e.upcoming ? ' <span class="venue-upcoming-pill">예정</span>' : ''}</td>`;
  };
  const body = entries.map(([key, f]) => {
    const eds = f.editions || {};
    const winners = Object.values(eds).reduce((n, e) => n + (e.upcoming ? 0 : Number(e.later_winners_total) || 0), 0);
    const same = f.same_house?.is_outcome || (f.same_house?.outcome_programs || []).length;
    return `
    <tr>
      <td class="col-name" data-label="페스티벌"><a href="#/festival/${encodeURIComponent(key)}"><strong>${escapeHtml(f.label || key)}</strong></a>${same ? ' <span title="같은 주최 수상·선정은 \'그 뒤 수상·선정\'에서 뺌">⚠️</span>' : ''}${f.kind && f.kind !== 'lineup' ? ` <span class="small muted">${festivalKindLabel(f.kind)}</span>` : ''}</td>
      ${years.map(y => cell(eds[y])).join('')}
      <td class="num" data-label="누적">${fmtInt(f.teams_total || 0)}팀</td>
      <td class="num" data-label="그 뒤 수상·선정">${fmtInt(winners)}팀</td>
    </tr>`;
  }).join('');
  return `
    <div class="table-wrap">
      <table class="data-table fest-matrix-table">
        <thead><tr><th>페스티벌 <span class="small muted">(공식 라인업이 아니면 종류 표시)</span></th>${years.map(y => `<th class="num">${escapeHtml(y)}</th>`).join('')}<th class="num">누적</th><th class="num">그 뒤 수상·선정</th></tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>`;
}

/** 날짜·장소만 있는 페스티벌 줄 — 라인업 페스티벌과 연결된 곳은 빼고, 최근 회차 날짜가 늦은 순 */
export function dateOnlyRows(catalog) {
  const latest = r => Object.entries(r.editions || {})
    .map(([y, e]) => (_span(e.dates) || [String(y), String(y)])[1]).sort().pop() || '';
  return (Array.isArray(catalog) ? catalog : []).filter(r => !r.festival)
    .sort((a, b) => latest(b).localeCompare(latest(a)) || String(a.name).localeCompare(String(b.name)));
}
