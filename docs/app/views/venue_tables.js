/**
 * 4-2 공연장 상세 '출연 팀' 표 + '공연' 표 — 정렬 · CSV 내려받기 · 375px 에선 카드형 줄.
 * 출연 팀: 후보 점수(순위) · 발굴 단계 · 정답 여부 · 이 무대 첫 출연일 · 공연 수
 * 공연: 날짜 · 출연진 · 출처(인디스트릿·상상마당·인디고·인스타 등)
 */
import {
  avatarHtml, escapeHtml, fmtInt, fmtNum, gradeBadgeHtml, naCell, playButtonHtml, renderTableCsvBtn, SOURCE_LABELS,
  STAGE_META, stageBadgeHtml, triggerTableCsvExport, updateSortHeaders, wireAvatarFallbacks,
} from '../ui.js';
import { entityCellHtml } from '../components/entity_cell.js';
import { kopisCreditHtml, showGroupSources } from '../components/source_credit.js';

const TEAMS_FIRST = 20;
const SHOWS_FIRST = 15;

function teamSortValue(r, col) {
  switch (col) {
    case 'name': return r.display_name;
    case 'first_here': return r.first_here || '';
    case 'last_here': return r.last_here || '';
    case 'score': return r.score ?? -1;
    case 'stage': return r.stage ?? -1;
    case 'grade': return { S: 3, A: 2, B: 1 }[r.grade] || 0;
    default: return r.gigs;
  }
}

function sortBy(rows, col, dir, valueFn) {
  const mult = dir === 'asc' ? 1 : -1;
  return [...rows].sort((a, b) => {
    const va = valueFn(a, col);
    const vb = valueFn(b, col);
    if (va === vb) return (b.gigs || 0) - (a.gigs || 0);
    return (typeof va === 'string' ? va.localeCompare(vb) : va - vb) * mult;
  });
}

/** 출연 팀 기본 순서: 지금 후보(상위 300) 먼저 점수 높은 순, 그다음 이 무대 공연 많은 순 */
export function sortVenueTeams(rows) {
  return [...rows].sort((a, b) => ((b.score ?? -Infinity) - (a.score ?? -Infinity)) || ((b.gigs || 0) - (a.gigs || 0))
    || String(a.display_name || a.team_key).localeCompare(String(b.display_name || b.team_key)));
}

const CONF_WORD = { high: '높음', mid: '보통', low: '낮음' };

/** 품질 기준 꼬리표 글자(docs/metadata_quality.md — 출처·확인 날짜·확신도): '확인 2026-11-29 · 확신도 높음' */
export function qualityTagText({ checked = null, confidence = null } = {}) {
  const parts = [checked ? `확인 ${checked}` : '확인 날짜 없음'];
  if (confidence) parts.push(`확신도 ${CONF_WORD[confidence] || confidence}`);
  return parts.join(' · ');
}

/** 근거 링크 줄 — 마스터 목록 sources(공식 인스타·인디고·KOPIS·기사). http(s) 주소만. */
export function venueSourcesHtml(sources) {
  const ok = (Array.isArray(sources) ? sources : []).filter(x => /^https?:\/\//.test(String(x?.url || '')));
  if (!ok.length) return '';
  return `<p class="small muted venue-sources">근거 링크: ${ok.map(x => `<a href="${escapeHtml(x.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(x.note || x.url)} ↗</a>`).join(' · ')}</p>`;
}

function outcomeCell(r) {
  if (!r.grade) return naCell('수상·선정 기록이 없습니다', { label: '없음' });
  const after = r.first_outcome && r.first_here && r.first_outcome > r.first_here;
  return `<span class="venue-team-outcome">${gradeBadgeHtml(r.grade)}<span class="small muted">${escapeHtml(r.first_outcome || '')}${after ? ' · 이 무대 뒤' : ''}</span></span>`;
}

/** 출연 팀 표 한 줄 — 사진·▶ 바로 듣기 포함 (다른 팀 목록과 같은 모양, docs/ui_review_2026-11-28.md) */
export function venueTeamRowHtml(r) {
  const name = r.display_name || r.team_key;
  return `
    <tr>
      <td data-label="팀" class="col-name">${entityCellHtml({
        avatar: avatarHtml(r.team_key, name, 28, { shape: 'circle', genre: r.primary_genre }),
        name: `<a href="#/team/${encodeURIComponent(r.team_key)}"><strong>${escapeHtml(name)}</strong></a>`,
        title: name,
        sub: r.primary_genre ? escapeHtml(r.primary_genre) : '',
        actions: playButtonHtml(r.team_key, name, { variant: 'icon' }),
      })}</td>
      <td class="num" data-label="공연 수">${fmtInt(r.gigs)}회${r.upcoming ? ` <span class="small muted">+예정 ${fmtInt(r.upcoming)}</span>` : ''}</td>
      <td class="mono col-fit" data-label="첫 출연">${escapeHtml(r.first_here || '—')}</td>
      <td class="mono col-fit" data-label="마지막">${escapeHtml(r.last_here || '—')}</td>
      <td class="num" data-label="후보 점수">${r.score !== null && r.score !== undefined ? `${fmtNum(r.score, 2)} <span class="small muted num-suffix">#${fmtInt(r.rank)}</span>` : naCell('지금 후보 상위 300팀 밖입니다', { label: '—' })}</td>
      <td class="col-fit" data-label="발굴 단계">${r.stage !== null && r.stage !== undefined ? stageBadgeHtml(r.stage, { short: true }) : naCell('발굴 단계를 계산하지 않은 팀입니다', { label: '—' })}</td>
      <td data-label="수상·선정">${outcomeCell(r)}</td>
    </tr>`;
}

function sourceLabels(teams) {
  return [...new Set(teams.map(t => t.source).filter(Boolean))].map(s => SOURCE_LABELS[s] || s).join(' · ');
}

function showRowHtml(g) {
  return `
    <tr class="${g.isUpcoming ? 'is-upcoming' : ''}">
      <td class="mono col-fit" data-label="날짜">${escapeHtml(g.date)}${g.isUpcoming ? ' <span class="venue-upcoming-pill">예정</span>' : ''}</td>
      <td data-label="출연진">${g.teams.map(t => `<a class="venue-show-team-link" href="#/team/${encodeURIComponent(t.team_key)}">${escapeHtml(t.display_name)}</a>`).join(' · ')} <span class="small muted">(${fmtInt(g.teams.length)}팀)</span></td>
      <td data-label="출처">${escapeHtml(sourceLabels(g.teams) || '—')}</td>
    </tr>`;
}

/**
 * @param {HTMLElement} root 공연장 화면
 * @param {{ venue: string, asOf: string, teams: object[], showGroups: object[],
 *           candByKey: Map<string,{score:number, rank:number}>, stageByTeam: Map<string, number> }} ctx
 */
export function mountVenueTables(root, ctx) {
  const teams = ctx.teams.map(t => ({
    ...t,
    score: ctx.candByKey.get(t.team_key)?.score ?? null,
    rank: ctx.candByKey.get(t.team_key)?.rank ?? null,
    stage: ctx.stageByTeam.has(t.team_key) ? ctx.stageByTeam.get(t.team_key) : null,
  }));
  const safeName = ctx.venue.replace(/[^a-zA-Z0-9가-힣_-]+/g, '_');
  let teamSort = { col: 'default', dir: 'desc' };   // 기본 = 지금 후보 먼저(sortVenueTeams) — 머리줄을 누르면 그 칸으로
  let teamLimit = TEAMS_FIRST;
  let showDir = 'desc';
  let showLimit = SHOWS_FIRST;

  const teamsCsv = () => ({
    filename: `crate_digger_venue_teams_${safeName}_${ctx.asOf}.csv`,
    headers: ['팀', '공연 수', '예정', '첫 출연', '마지막', '후보 점수', '후보 순위', '발굴 단계', '수상·선정 등급', '첫 수상·선정일'],
    rows: (teamSort.col === 'default' ? sortVenueTeams(teams) : sortBy(teams, teamSort.col, teamSort.dir, teamSortValue)).map(r => [
      r.display_name, r.gigs, r.upcoming, r.first_here, r.last_here,
      r.score ?? '', r.rank ?? '', r.stage !== null ? (STAGE_META[r.stage]?.label || r.stage) : '', r.grade, r.first_outcome,
    ]),
  });
  const showsCsv = () => ({
    filename: `crate_digger_venue_shows_${safeName}_${ctx.asOf}.csv`,
    headers: ['날짜', '예정', '출연 팀 수', '출연진', '출처'],
    rows: ctx.showGroups.map(g => [g.date, g.isUpcoming ? '예정' : '', g.teams.length, g.teams.map(t => t.display_name).join(' / '), sourceLabels(g.teams)]),
  });

  function paintTeams() {
    const el = root.querySelector('#venueTeamsBlock');
    if (!el) return;
    const sorted = teamSort.col === 'default' ? sortVenueTeams(teams) : sortBy(teams, teamSort.col, teamSort.dir, teamSortValue);
    const shown = sorted.slice(0, teamLimit);
    const th = (col, label, cls = '') => `<th class="sortable ${cls}" data-vt-sort="${col}" tabindex="0">${label}</th>`;
    el.innerHTML = `
      <div class="block-head">
        <div><h2>출연 팀</h2><span class="block-meta">이 무대에 선 ${fmtInt(teams.length)}팀 · ${teamSort.col === 'default' ? '지금 후보 먼저(점수 순), 그다음 공연 많은 순' : '머리줄 기준 정렬'} · 머리줄을 누르면 정렬</span></div>
        ${teams.length ? `<div class="block-head-actions">${renderTableCsvBtn('btnVenueTeamsCsv', 'CSV 내려받기')}</div>` : ''}
      </div>
      ${teams.length ? `
        <div class="table-wrap">
          <table class="data-table stack-table venue-teams-table" id="venueTeamsTable">
            <thead><tr>${th('name', '팀')}${th('gigs', '공연 수', 'num')}${th('first_here', '첫 출연', 'col-fit')}${th('last_here', '마지막', 'col-fit')}${th('score', '후보 점수', 'num')}${th('stage', '발굴 단계', 'col-fit')}${th('grade', '수상·선정')}</tr></thead>
            <tbody>${shown.map(venueTeamRowHtml).join('')}</tbody>
          </table>
        </div>
        ${sorted.length > shown.length ? `<div class="more-row"><span>${fmtInt(shown.length)} / ${fmtInt(sorted.length)}팀</span><button type="button" class="btn btn-sm" data-vt-more="1">${fmtInt(Math.min(20, sorted.length - shown.length))}팀 더 보기</button><button type="button" class="btn btn-sm" data-vt-all="1">모두 보기</button></div>` : ''}
      ` : '<p class="muted small" style="margin:0;">이 공연장의 출연 기록이 없습니다.</p>'}`;
    updateSortHeaders(el.querySelector('#venueTeamsTable'), teamSort.col, teamSort.dir, 'vtSort');
    wireAvatarFallbacks(el);
  }

  function paintShows() {
    const el = root.querySelector('#venueRecentShowsBlock');
    if (!el) return;
    const sorted = [...ctx.showGroups].sort((a, b) => (showDir === 'asc' ? a.date.localeCompare(b.date) : b.date.localeCompare(a.date)));
    const shown = sorted.slice(0, showLimit);
    el.innerHTML = `
      <div class="block-head">
        <div><h2>공연</h2><span class="block-meta">${ctx.totalNights && ctx.totalNights > sorted.length ? `최근 ${fmtInt(sorted.length)}일 표시 (전체 ${fmtInt(ctx.totalNights)}일 중 — 오래된 기록은 CSV에도 빠짐)` : `공연 날짜 ${fmtInt(sorted.length)}일`} · 팀 이름을 누르면 팀 상세로</span></div>
        ${sorted.length ? `<div class="block-head-actions">${renderTableCsvBtn('btnVenueShowsCsv', 'CSV 내려받기')}</div>` : ''}
      </div>
      ${sorted.length ? `
        <div class="table-wrap">
          <table class="data-table stack-table venue-shows-table" id="venueShowsTable">
            <thead><tr><th class="sortable" data-vs-sort="date" tabindex="0">날짜</th><th>출연진</th><th>출처</th></tr></thead>
            <tbody>${shown.map(showRowHtml).join('')}</tbody>
          </table>
        </div>
        ${sorted.length > shown.length ? `<div class="more-row"><span>${fmtInt(shown.length)} / ${fmtInt(sorted.length)}일</span><button type="button" class="btn btn-sm" data-vs-more="1">20일 더 보기</button></div>` : ''}
        ${kopisCreditHtml(showGroupSources(ctx.showGroups))}
      ` : '<p class="muted small" style="margin:0;">현재 데이터에 이 공연장의 공연 기록이 없습니다.</p>'}`;
    updateSortHeaders(el.querySelector('#venueShowsTable'), 'date', showDir, 'vsSort');
  }

  const onTeams = (e) => {
    const th = e.target.closest('[data-vt-sort]');
    if (th) {
      const col = th.dataset.vtSort;
      teamSort = teamSort.col === col
        ? { col, dir: teamSort.dir === 'desc' ? 'asc' : 'desc' }
        : { col, dir: col === 'name' || col === 'first_here' ? 'asc' : 'desc' };
      paintTeams();
      root.querySelector(`[data-vt-sort="${col}"]`)?.focus();
      return;
    }
    if (e.target.closest('[data-vt-more]')) { teamLimit += 20; paintTeams(); return; }
    if (e.target.closest('[data-vt-all]')) { teamLimit = teams.length; paintTeams(); return; }
    if (e.target.closest('#btnVenueTeamsCsv')) triggerTableCsvExport(teamsCsv());
  };
  const onShows = (e) => {
    if (e.target.closest('[data-vs-sort]')) {
      showDir = showDir === 'desc' ? 'asc' : 'desc';
      paintShows();
      root.querySelector('[data-vs-sort]')?.focus();
      return;
    }
    if (e.target.closest('[data-vs-more]')) { showLimit += 20; paintShows(); return; }
    if (e.target.closest('#btnVenueShowsCsv')) triggerTableCsvExport(showsCsv());
  };
  const keyToClick = handler => (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('th.sortable')) {
      e.preventDefault();
      handler(e);
    }
  };
  const teamsEl = root.querySelector('#venueTeamsBlock');
  const showsEl = root.querySelector('#venueRecentShowsBlock');
  teamsEl?.addEventListener('click', onTeams);
  teamsEl?.addEventListener('keydown', keyToClick(onTeams));
  showsEl?.addEventListener('click', onShows);
  showsEl?.addEventListener('keydown', keyToClick(onShows));
  paintTeams();
  paintShows();
  return { teamsCsv, showsCsv };
}
