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

function evidenceText(a) {
  const ev = Array.isArray(a?.evidence) ? a.evidence[0] : null;
  if (!ev) return '';
  const where = ev.venue || ev.program || ev.source || '';
  return where ? ` (${[where, ev.date].filter(Boolean).join(' ')})` : '';
}

/**
 * @param {{ alerts?: {alerts: object[]}, health?: object, review?: {teams:number, rows:number, byReason:[string, number][]}|null,
 *           releases?: {team_key:string, name?:string, date:string, rank?:number}[] }} d  releases = 이번 주 새로 발매한 상위 후보
 * @returns {{kind:string, tone:string, text:string, evidence:{href:string,label:string}, go:{href:string,label:string}}[]}
 */
export function briefItems({ alerts = null, health = null, review = null, releases = [] } = {}) {
  const list = Array.isArray(alerts?.alerts) ? alerts.alerts : [];
  const items = [];

  // past_outcome(옛 기록 되짚기)은 빼고, '늦게 확인'(몇 달 전 일을 오늘 알게 된 것)은 이번 주 수에서 빼 따로 한마디
  const news = list.filter(a => a.type === 'new_outcome' || a.type === 'new_selection');
  const fresh = news.filter(a => !a.late);
  const lateN = news.length - fresh.length;
  if (fresh.length) {
    items.push({ kind: 'outcome', tone: 'focus',
      text: `이번 주 새 수상·선정 ${fresh.length}건 (수상 ${fresh.filter(a => a.type === 'new_outcome').length} · 선정·지원 ${fresh.filter(a => a.type === 'new_selection').length}) — ${names(fresh)}${lateN ? ` · 늦게 확인 ${lateN}건은 알림에` : ''}`,
      evidence: { href: '#/alerts', label: '알림 근거' },
      go: { href: fresh.length === 1 ? `#/team/${encodeURIComponent(fresh[0].team_key)}` : '#/alerts', label: fresh.length === 1 ? '팀 보기' : '모두 보기' } });
  }

  const rises = list.filter(a => RISE_TYPES.includes(a.type))
    .sort((x, y) => (Number(y.importance) || 0) - (Number(x.importance) || 0));
  if (rises.length) {
    const top = rises[0];
    const rest = rises.length > 1 ? ` · 그 밖에 ${rises.length - 1}팀` : '';
    items.push({ kind: 'rise', tone: 'focus',
      text: `갑자기 오른 팀: ${top.name || top.team_key} — ${top.text || ''}${evidenceText(top)}${rest}`,
      evidence: { href: '#/alerts', label: '알림 근거' },
      go: { href: `#/team/${encodeURIComponent(top.team_key)}`, label: '팀 보기' } });
  }

  const stage = list.filter(a => a.type === 'big_venue_first' || a.type === 'festival_first');   // 큰 공연장·큰 페스티벌 첫 출연 (옛 기록 추가는 뺌)
  if (stage.length) {
    items.push({ kind: 'stage', tone: 'focus',
      text: `처음 큰 무대 ${stage.length}팀 — ${names(stage)}`,
      evidence: { href: '#/alerts', label: '알림 근거' },
      go: { href: stage.length === 1 ? `#/team/${encodeURIComponent(stage[0].team_key)}` : '#/alerts', label: stage.length === 1 ? '팀 보기' : '모두 보기' } });
  }

  const rel = (Array.isArray(releases) ? releases : []).slice()
    .sort((x, y) => (Number(x.rank) || Infinity) - (Number(y.rank) || Infinity));
  if (rel.length) {
    items.push({ kind: 'release', tone: 'focus',
      text: `이번 주 새로 발매한 상위 후보 ${rel.length}팀 — ${names(rel)}`,
      evidence: { href: '#/discover', label: '후보 목록' },
      go: { href: `#/team/${encodeURIComponent(rel[0].team_key)}/events`, label: '맨 위 팀 보기' } });
  }

  const issues = Array.isArray(health?.issues) ? health.issues : [];
  if (issues.length) {
    const first = issues[0];
    const msg = first.message || first.text || '';
    items.push({ kind: 'data', tone: (first.severity || first.level) === 'error' ? 'bad' : 'warn',
      text: `데이터 이상: ${msg}${issues.length > 1 ? ` 외 ${issues.length - 1}건` : ''}`,
      evidence: { href: '#/verify/quality', label: '수집 상태' },
      go: { href: '#/verify/quality', label: '데이터 품질' } });
  } else {
    items.push({ kind: 'data', tone: 'ok',
      text: `데이터: ${health?.summaryLabel || '수집 정상'}`,
      evidence: { href: '#/verify/quality', label: '수집 상태' },
      go: { href: '#/verify/quality', label: '데이터 품질' } });
  }

  if (review && review.rows > 0) {
    const top = (review.byReason || []).slice(0, 2).map(([label, n]) => `${label} ${n}`).join(' · ');
    items.push({ kind: 'review', tone: 'warn',
      text: `사람이 확인할 팀 ${review.teams}팀(${review.rows}건)${top ? ` — 먼저 ${top}` : ''}`,
      evidence: { href: '#/review', label: '검수 목록' },
      go: { href: '#/review', label: '검수하기' } });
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

/** '지금 확인할 것' 블록 — 홈 맨 위(화면 제목 h1) */
export function briefHtml(items, { asOf = '' } = {}) {
  const rows = (items || []).map(it => `
      <li class="hb-row is-${escapeHtml(it.tone || 'ok')}" data-brief="${escapeHtml(it.kind)}">
        <span class="hb-dot" aria-hidden="true"></span>
        <span class="hb-text">${escapeHtml(it.text)}</span>
        <span class="hb-links"><a class="hb-ev" href="${escapeHtml(it.evidence.href)}">${escapeHtml(it.evidence.label)}</a><a class="btn btn-sm hb-go" href="${escapeHtml(it.go.href)}">${escapeHtml(it.go.label)} →</a></span>
      </li>`).join('');
  return `
    <section class="block home-brief" aria-label="지금 확인할 것">
      <div class="block-head">
        <h1 class="home-brief-title">지금 확인할 것</h1>
        <span class="block-meta">${asOf ? `기준 ${escapeHtml(asOf)} · ` : ''}이번 주 이슈와 확인할 데이터</span>
      </div>
      <ul class="hb-list">${rows}</ul>
    </section>`;
}
