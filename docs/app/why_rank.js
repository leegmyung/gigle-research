/**
 * 발굴 '주목 이유' 한 줄 — 그 팀만의 다른 점이 앞에 오게 (2026-11-29 발굴 2차 정리).
 * 예전 plainWhyLine(ui.js)은 늘 같은 순서라 상위 100팀 거의 모두가 '최근 2년 공연장 N곳 · 수상 팀과 같은 무대 …'로 같았다.
 * 여기서는 이유마다 목록 안에서 몇 팀에 나오는지 세어, 드문 이유를 앞에 두고 흔한 이유는 뒤로 보낸다.
 * 새 재료: 첫 발매 N개월(24개월 안) · 서울 밖 기반 도시 · 최근 1년 안에 더 큰 무대 첫 출연(venue_ladder.json) ·
 * 늦깎이(teams.csv late_bloomer — config/debut_overrides.json 에서 내보냄, 2026-11-29).
 * 쓰는 곳: views/candidates.js · 시험: tests/js/why_rank.test.mjs
 */
import { venueSizeLabel } from './easy_terms.js';

const MAX_PARTS = 3;
const RECENT_RELEASE_MONTHS = 24;
const RECENT_RISE_DAYS = 365;
const DAY_MS = 86400000;

function monthsBetween(fromIso, toIso) {
  const a = new Date(`${String(fromIso).slice(0, 10)}T00:00:00Z`);
  const b = new Date(`${String(toIso).slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(a.getTime()) || Number.isNaN(b.getTime())) return null;
  const m = (b.getUTCFullYear() - a.getUTCFullYear()) * 12 + (b.getUTCMonth() - a.getUTCMonth()) - (b.getUTCDate() < a.getUTCDate() ? 1 : 0);
  return m;
}

function daysBetween(fromIso, toIso) {
  const a = Date.parse(`${String(fromIso).slice(0, 10)}T00:00:00Z`);
  const b = Date.parse(`${String(toIso).slice(0, 10)}T00:00:00Z`);
  return Number.isNaN(a) || Number.isNaN(b) ? null : Math.round((b - a) / DAY_MS);
}

/**
 * 한 팀의 이유 재료 [{key, level, text}] — 점수 재료(ui.js plainWhyLine과 같은 기준) 뒤에 새 재료.
 * level: 클수록 눈에 띔(공연장 수·매체 수·선정 단계, 첫 발매는 최근일수록 큼, 있다/없다 이유는 1).
 * @param {object} r 발굴 줄 (venues·pts_venues·best_stage·first_release·home_city …)
 * @param {{asOf?:string, ladderTeams?:Object<string,{first?:string,max?:string,steps?:number,rise_date?:string|null}>}} ctx
 * @returns {{key:string, level:number, text:string}[]}
 */
export function whyParts(r, ctx = {}) {
  const n = k => Number(r[k]) || 0;
  const parts = [];
  if (n('venues') >= 2 && n('pts_venues') > 0) parts.push({ key: 'venues', level: n('venues'), text: `최근 2년 공연장 ${r.venues}곳` });
  if (n('best_stage') >= 1 && n('pts_stage') > 0) parts.push({ key: 'stage', level: n('best_stage'), text: `선정 ${r.best_stage}단계` });
  if (n('peer_winner') > 0 && n('pts_winner') > 0) parts.push({ key: 'winner', level: 1, text: '수상 팀과 같은 무대' });
  if (n('recent180') >= 2 && n('pts_recent') > 0) parts.push({ key: 'recent', level: n('recent180'), text: `최근 6개월 ${r.recent180}건` });
  if (n('outlets') >= 1 && n('pts_outlets') > 0) parts.push({ key: 'outlets', level: n('outlets'), text: `신인 소개 매체 ${r.outlets}곳` });
  if (n('context_outlets') >= 1 && n('pts_context') > 0) parts.push({ key: 'context', level: n('context_outlets'), text: `큰 매거진 ${r.context_outlets}곳` });
  // 점수 v3 (2026-12-01): 발매 수가 후보 평균보다 많아 점수가 오른 팀만
  if (n('rel12') >= 1 && n('pts_release') > 0) parts.push({ key: 'release', level: n('rel12'), text: `최근 1년 발매 ${r.rel12}건` });
  if (n('n_branch') >= 2 && parts.length < MAX_PARTS) parts.push({ key: 'branch', level: n('n_branch'), text: `${r.n_branch}종류(공연·매거진·선정)에서 언급` });

  if (r.first_release && ctx.asOf) {
    const m = monthsBetween(r.first_release, ctx.asOf);
    if (m !== null && m >= 0 && m <= RECENT_RELEASE_MONTHS) parts.push({ key: 'debut', level: -m, text: m === 0 ? '첫 발매 1개월 안' : `첫 발매 ${m}개월` });
  }
  if (r.late_bloomer === true) {
    const yr = /^\d{4}/.test(String(r.first_release || '')) ? String(r.first_release).slice(0, 4) : '';
    parts.push({ key: 'late', level: 1, text: yr ? `늦깎이 (${yr}년 데뷔)` : '늦깎이' });
  }
  const city = String(r.home_city || '').trim();
  if (city && city !== '서울') parts.push({ key: 'local', level: 1, text: `${city} 기반` });
  const lad = ctx.ladderTeams?.[r.team_key];
  if (lad && Number(lad.steps) > 0 && lad.rise_date && ctx.asOf) {
    const d = daysBetween(lad.rise_date, ctx.asOf);
    if (d !== null && d >= 0 && d <= RECENT_RISE_DAYS) parts.push({ key: 'rise', level: 1, text: `${venueSizeLabel(lad.max)} 무대 첫 출연 (${String(lad.rise_date).slice(0, 7)})` });
  }
  return parts;
}

/**
 * 줄에 이유 재료(첫 발매·활동 도시·늦깎이)를 채운 새 객체 — 발굴·차트·홈이 같은 방식으로 (원본은 바꾸지 않음).
 * @param {object} r 후보 줄 (team_key)
 * @param {{firstReleaseByTeam?:Map<string,string>, teamCitiesByTeam?:Map<string,{home_city?:string}>, lateBloomers?:Set<string>}} state appState
 */
export function whyFacts(r, state = {}) {
  const key = r.team_key;
  return {
    ...r,
    first_release: state.firstReleaseByTeam?.get(key) || r.first_release || '',
    home_city: state.teamCitiesByTeam?.get(key)?.home_city || r.home_city || '',
    late_bloomer: Boolean(state.lateBloomers?.has(key)),
  };
}

/**
 * 목록 전체를 보고 팀마다 '주목 이유' 한 줄 — 목록에서 '이 값 이상인 팀'이 적은 이유가 앞, 같으면 원래 순서. 이유가 없는 팀은 넣지 않음.
 * @param {object[]} rows
 * @returns {Map<string,string>} team_key → '부산 기반 · 최근 2년 공연장 7곳 · …'
 */
export function rankWhyLines(rows, ctx = {}) {
  const partsByKey = new Map(rows.map(r => [r.team_key, whyParts(r, ctx)]));
  // 이유 종류마다 목록 안 팀들의 level 모음 → '이 값 이상인 팀 수'가 적을수록 드문(눈에 띄는) 이유
  const levelsByReason = new Map();
  for (const parts of partsByKey.values()) {
    for (const p of parts) levelsByReason.set(p.key, [...(levelsByReason.get(p.key) || []), p.level]);
  }
  const atLeast = p => (levelsByReason.get(p.key) || []).filter(v => v >= p.level).length;
  const out = new Map();
  for (const [key, parts] of partsByKey) {
    if (!parts.length) continue;
    const ordered = parts
      .map((p, i) => ({ ...p, i, f: atLeast(p) }))
      .sort((a, b) => a.f - b.f || a.i - b.i);
    out.set(key, ordered.slice(0, MAX_PARTS).map(p => p.text).join(' · '));
  }
  return out;
}
