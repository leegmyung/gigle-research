/**
 * 홈 맨 위 '지금 확인할 것' — 현재 현황 브리핑 (2026-11-29 사용자 요청).
 * 내가 담은 팀이 아니라 지금 무엇이 이슈이고 확인할 데이터가 무엇인지: 진짜 새 수상·선정, 갑자기 오른 팀과 이유,
 * 처음 큰 무대, 데이터 이상, 사람이 확인할 팀(#/review). 각 줄 = 한 문장 + 근거 링크 + 바로 가기.
 * 순수 함수 (tests/js/review_brief.test.mjs).
 */
import { escapeHtml } from './ui.js';

const NAMES_SHOWN = 3;
const RISE_TYPES = ['rank_jump', 'spike', 'stage_up'];

function names(list) {
  const shown = list.slice(0, NAMES_SHOWN).map(a => a.name || a.team_key).join(', ');
  return list.length > NAMES_SHOWN ? `${shown} 외 ${list.length - NAMES_SHOWN}` : shown;
}

/** 줄 글에 이름이 나온 팀 [{ key, name }] — briefHtml 이 그 이름을 팀 링크로 바꾼다 (이름 = 링크, docs/layout_rules.md 4절) */
function shownTeams(list) {
  return list.slice(0, NAMES_SHOWN).map(a => ({ key: a.team_key, name: a.name || a.team_key }));
}

function evidenceText(a) {
  const ev = Array.isArray(a?.evidence) ? a.evidence[0] : null;
  if (!ev) return '';
  const where = ev.venue || ev.program || ev.source || '';
  return where ? ` (${[where, ev.date].filter(Boolean).join(' ')})` : '';
}

/**
 * @param {{ alerts?: {alerts: object[]}, health?: object, review?: {teams:number, rows:number, byReason:[string, number][]}|null,
 *           releases?: {team_key:string, name?:string, date:string, rank?:number}[],
 *           calendar?: {lines?: string[], overdue?: object[]}|null, predictions?: {lists?: object[]}|null, inbox?: {open:number}|null }} d
 *   releases = 이번 주 새로 발매한 상위 후보 · calendar = docs/data/outcome_calendar.json · predictions = docs/predictions/index.json
 *   inbox = docs/data/review_inbox.json (웹에서 올린 검수 결과 중 아직 반영 안 된 수 open — 0이면 줄 없음)
 * @returns {{kind:string, tone:string, text:string, evidence:{href:string,label:string}, go:{href:string,label:string}}[]}
 */
export function briefItems({ alerts = null, health = null, review = null, releases = [], calendar = null, predictions = null, inbox = null } = {}) {
  const list = Array.isArray(alerts?.alerts) ? alerts.alerts : [];
  const items = [];

  // past_outcome(옛 기록 되짚기)은 빼고, '늦게 확인'(몇 달 전 일을 오늘 알게 된 것)은 이번 주 수에서 빼 따로 한마디
  const news = list.filter(a => a.type === 'new_outcome' || a.type === 'new_selection');
  const fresh = news.filter(a => !a.late);
  const lateN = news.length - fresh.length;
  if (fresh.length) {
    items.push({ kind: 'outcome', tone: 'focus',
      text: `이번 주 새 수상·선정 ${fresh.length}건 (수상 ${fresh.filter(a => a.type === 'new_outcome').length} · 선정·지원 ${fresh.filter(a => a.type === 'new_selection').length}) — ${names(fresh)}${lateN ? ` · 늦게 확인 ${lateN}건은 알림에` : ''}`,
      evidence: { href: '#/alerts', label: '알림 근거' }, teams: shownTeams(fresh),
      go: { href: fresh.length === 1 ? `#/team/${encodeURIComponent(fresh[0].team_key)}` : '#/alerts', label: fresh.length === 1 ? '팀 보기' : '모두 보기' } });
  }

  const rises = list.filter(a => RISE_TYPES.includes(a.type))
    .sort((x, y) => (Number(y.importance) || 0) - (Number(x.importance) || 0));
  if (rises.length) {
    const top = rises[0];
    const rest = rises.length > 1 ? ` · 그 밖에 ${rises.length - 1}팀` : '';
    items.push({ kind: 'rise', tone: 'focus',
      text: `갑자기 오른 팀: ${top.name || top.team_key} — ${top.text || ''}${evidenceText(top)}${rest}`,
      evidence: { href: '#/alerts', label: '알림 근거' }, teams: shownTeams([top]),
      go: { href: `#/team/${encodeURIComponent(top.team_key)}`, label: '팀 보기' } });
  }

  const stage = list.filter(a => a.type === 'big_venue_first' || a.type === 'festival_first');   // 큰 공연장·큰 페스티벌 첫 출연 (옛 기록 추가는 뺌)
  if (stage.length) {
    items.push({ kind: 'stage', tone: 'focus',
      text: `처음 큰 무대 ${stage.length}팀 — ${names(stage)}`,
      evidence: { href: '#/alerts', label: '알림 근거' }, teams: shownTeams(stage),
      go: { href: stage.length === 1 ? `#/team/${encodeURIComponent(stage[0].team_key)}` : '#/alerts', label: stage.length === 1 ? '팀 보기' : '모두 보기' } });
  }

  const rel = (Array.isArray(releases) ? releases : []).slice()
    .sort((x, y) => (Number(x.rank) || Infinity) - (Number(y.rank) || Infinity));
  if (rel.length) {
    items.push({ kind: 'release', tone: 'focus',
      text: `이번 주 새로 발매한 상위 후보 ${rel.length}팀 — ${names(rel)}`,
      evidence: { href: '#/teams', label: '후보 목록' }, teams: shownTeams(rel),
      go: { href: `#/team/${encodeURIComponent(rel[0].team_key)}/events`, label: '맨 위 팀 보기' } });
  }

  items.push(...calendarItems(calendar), ...forwardItems(predictions));

  const issues = Array.isArray(health?.issues) ? health.issues : [];
  if (issues.length) {
    const first = issues[0];
    const msg = first.message || first.text || '';
    items.push({ kind: 'data', tone: (first.severity || first.level) === 'error' ? 'bad' : 'warn',
      text: `데이터 이상: ${msg}${issues.length > 1 ? ` 외 ${issues.length - 1}건` : ''}`,
      evidence: { href: '#/verify/quality', label: '수집 상태' },
      go: { href: '#/verify/quality', label: '데이터 품질' } });
  }
  // 이상이 없을 때 '데이터: 수집 정상' 줄은 두지 않음 — 위 머리줄과 맨 아래 근거 줄에 이미 있음 (2026-11-29 홈 정리)

  if (review && review.rows > 0) {
    const top = (review.byReason || []).slice(0, 2).map(([label, n]) => `${label} ${n}`).join(' · ');
    items.push({ kind: 'review', tone: 'warn',
      text: `사람이 확인할 팀 ${review.teams}팀(${review.rows}건)${top ? ` — 먼저 ${top}` : ''}`,
      evidence: { href: '#/review', label: '검수 목록' },
      go: { href: '#/review', label: '검수하기' } });
  }
  const pending = Number(inbox?.open);
  if (Number.isFinite(pending) && pending > 0) {
    items.push({ kind: 'inbox', tone: 'warn',
      text: `올린 검수 결과 ${pending}건 반영 대기 — 반영되면 규칙이 배워 비슷한 줄을 알아서 판정해요`,
      evidence: { href: '#/review', label: '검수 목록' },
      go: { href: '#/review', label: '검수 보기' } });
  }
  return items;
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const RELEASE_WEEK_DAYS = 7;

/** 기준일 전 7일 안에 새로 발매한 팀 (signals 발매 줄) — 기준일 형식이 이상하면 '' (묻지 않음) */
export function releaseWeekSql(asOf) {
  if (!ISO_DATE.test(String(asOf || ''))) return '';
  return `SELECT team_key, CAST(MAX(signal_date) AS VARCHAR) AS date FROM signals
    WHERE branch = '발매' AND signal_date > DATE '${asOf}' - INTERVAL ${RELEASE_WEEK_DAYS} DAY AND signal_date <= DATE '${asOf}'
    GROUP BY team_key`;
}

/**
 * 이번 주 발매 팀 중 상위 후보만, 순위순
 * @param {{team_key:string, date:string}[]|null} rows
 * @param {Map<string,{rank:number, display_name:string}>} candRankMap
 */
export function weekReleases(rows, candRankMap) {
  return (Array.isArray(rows) ? rows : [])
    .filter(r => candRankMap?.has(r.team_key))
    .map(r => ({ team_key: r.team_key, date: String(r.date || ''), rank: candRankMap.get(r.team_key).rank, name: candRankMap.get(r.team_key).display_name || r.team_key }))
    .sort((a, b) => a.rank - b.rank);
}

const CALENDAR_SHOWN = 2;

/** 곧 발표(앞 2줄) · 늦어진 발표(⚠️ 한 줄) — scripts 가 만든 outcome_calendar.json */
function calendarItems(calendar) {
  const out = [];
  const lines = Array.isArray(calendar?.lines) ? calendar.lines.filter(Boolean) : [];
  if (lines.length) {
    const more = lines.length > CALENDAR_SHOWN ? ` 외 ${lines.length - CALENDAR_SHOWN}` : '';
    out.push({ kind: 'calendar', tone: 'ok',
      text: `곧 발표: ${lines.slice(0, CALENDAR_SHOWN).map(l => String(l).replace(/^곧 발표:\s*/, '')).join(' · ')}${more}`,   // '곧 발표:'는 한 번만
      evidence: { href: '#/verify/grades', label: '수상·선정 규칙' },
      go: { href: '#/verify/grades', label: '발표 일정' } });
  }
  const overdue = Array.isArray(calendar?.overdue) ? calendar.overdue : [];
  if (overdue.length) {
    const first = overdue[0];
    const name = first.label || first.line || first.program || '';
    const end = Array.isArray(first.window) ? first.window[1] : '';
    out.push({ kind: 'overdue', tone: 'warn',
      text: `⚠️ 발표 예정이 지났는데 결과가 아직 없어요: ${name}${end ? ` (예상 ${end}까지)` : ''}${overdue.length > 1 ? ` 외 ${overdue.length - 1}` : ''}`,
      evidence: { href: '#/verify/quality', label: '수집 상태' },
      go: { href: '#/verify/grades', label: '발표 일정' } });
  }
  return out;
}

/** 예측 명단(미리 고정해 둔 상위 명단) — 가장 최근 명단의 고정 일수·적중 수 */
function forwardItems(predictions) {
  const lists = Array.isArray(predictions?.lists) ? predictions.lists : [];
  if (!lists.length) return [];
  const latest = lists.reduce((a, b) => (String(b.date) > String(a.date) ? b : a));
  const answers = Object.values(latest.answers || {});
  const widest = answers.reduce((a, b) => (Number(b.k) > Number(a?.k || 0) ? b : a), null);
  const hits = Array.isArray(widest?.hits) ? widest.hits.length : 0;
  return [{ kind: 'forward', tone: 'ok',
    text: `예측 명단 고정 ${Number(latest.days) || 0}일째 · 적중 ${hits}${widest?.k ? ` (상위 ${widest.k} 중)` : ''}`,
    evidence: { href: '#/verify/forward', label: '고정 명단' },
    go: { href: '#/verify/forward', label: '앞으로 검증' } }];
}

/** '지금 확인할 것' 블록 — 홈 맨 위(화면 제목 h1) */
const escRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** 줄 글(escape 뒤)의 팀 이름을 팀 링크로 — 긴 이름부터, 낱말 경계에서 처음 한 번만 */
function linkTeamNames(text, teams) {
  let html = escapeHtml(text);
  const links = [];
  const sorted = [...(teams || [])].filter(t => t?.key && t?.name).sort((a, b) => b.name.length - a.name.length);
  for (const t of sorted) {
    const re = new RegExp(`(^|[\\s,:(—])(${escRe(escapeHtml(t.name))})(?=$|[\\s,)])`);
    if (!re.test(html)) continue;
    html = html.replace(re, (m, pre) => `${pre}\u0000${links.length}\u0000`);
    links.push(`<a class="hb-name" href="#/team/${encodeURIComponent(t.key)}">${escapeHtml(t.name)}</a>`);
  }
  return html.replace(/\u0000(\d+)\u0000/g, (m, i) => links[Number(i)]);
}

/**
 * @param {object[]} items briefItems 결과
 * @param {{asOf?:string, updated?:string, numbersHtml?:string, extraHtml?:string}} [o] updated = venue_filters.updatedLine (팀 목록·공연장과 같은 '최근 업데이트' 줄)
 *   numbersHtml = '이번 주 숫자' 한 줄(이미 escape 된 조각, 예전 홈 접힘에서 옮김) · extraHtml = 그 아래 덧붙일 줄(데이터 품질 대비 등)
 */
export function briefHtml(items, { asOf = '', updated = '', numbersHtml = '', extraHtml = '' } = {}) {
  const rows = (items || []).map(it => {
    // 팀 이름이 이미 링크면 그 팀으로 가는 '팀 보기' 단추는 두지 않는다 (사용자 지시 '이름 누르면 바로, 옆에 뭐 더 두지 말고')
    const goTeam = it.teams?.length && String(it.go?.href || '').startsWith('#/team/');
    const go = goTeam ? '' : `<a class="btn btn-sm hb-go" href="${escapeHtml(it.go.href)}">${escapeHtml(it.go.label)} →</a>`;
    // 근거와 바로 가기가 같은 곳이면 단추 하나만 (2026-12-01 메뉴 A안 2단계 — 같은 곳으로 가는 링크 두 개 B3)
    const sameDest = go && it.evidence?.href === it.go?.href;
    const ev = sameDest ? '' : `<a class="hb-ev" href="${escapeHtml(it.evidence.href)}">${escapeHtml(it.evidence.label)}</a>`;
    return `
      <li class="hb-row is-${escapeHtml(it.tone || 'ok')}" data-brief="${escapeHtml(it.kind)}">
        <span class="hb-dot" aria-hidden="true"></span>
        <span class="hb-text">${linkTeamNames(it.text, it.teams)}</span>
        <span class="hb-links">${ev}${go}</span>
      </li>`;
  }).join('');
  return `
    <section class="block home-brief" aria-label="지금 확인할 것">
      <div class="block-head">
        <h1 class="home-brief-title">지금 확인할 것</h1>
        <span class="block-meta">${escapeHtml([updated, asOf ? `기준 ${asOf}` : ''].filter(Boolean).join(' · '))}</span>
      </div>
      ${rows ? `<ul class="hb-list">${rows}</ul>` : '<p class="small muted hb-empty">지금 확인할 일이 없어요.</p>'}
      ${numbersHtml ? `<p class="hb-numbers small muted">이번 주 숫자 ${numbersHtml}</p>` : ''}
      ${extraHtml || ''}
    </section>`;
}
