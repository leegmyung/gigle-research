/**
 * 팀 페이지 '지금까지' 한 줄 타임라인 · 최근 공연(KOPIS 꼬리표·지방 강조) · 사건 줄 출처 꼬리표 (2026-11-29).
 * 첫 발매 → 첫 공연 → 첫 응모 → 첫 선정 → 첫 큰 무대 … 처럼 '처음 일어난 일'만 날짜순 점으로 보여 주고,
 * 점을 누르면 사건 탭으로 간다. 순수 함수 (tests/js/team_story.test.mjs).
 */
import { escapeHtml, SOURCE_LABELS } from './ui.js';

const STORY_MAX = 8;
const STORY_MIN = 2;
const RECENT_GIGS_MAX = 8;
const HOME_CITY = '서울';
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

const isApplicant = s => String(s?.program || '').endsWith('_applicant');
const dateOf = s => String(s?.signal_date || s?.date || '').slice(0, 10);
const sourceLabel = src => SOURCE_LABELS[src] || '';

/** 신호 종류별 '처음' 찾기 규칙 */
const SIGNAL_KINDS = [
  { key: 'release', label: '첫 발매', match: s => s.branch === '발매' },
  { key: 'gig', label: '첫 공연', match: s => s.branch === '공연' },
  { key: 'apply', label: '첫 응모', match: s => isApplicant(s) },
  { key: 'curation', label: '첫 매거진 소개', match: s => s.branch === '큐레이션' },
  { key: 'selection', label: '첫 선정·지원', match: s => s.branch === '선정·지원' && !isApplicant(s) },
];
const EVENT_KINDS = [
  { key: 'big_venue', label: '첫 큰 무대', kind: 'big_venue_first' },
  { key: 'festival', label: '첫 페스티벌', kind: 'festival_first' },
];
// 같은 날짜면 이 순서
const BIG_TIERS = new Set(['L', 'XL']);   // scripts/event_stars.py big_venue_first 와 같은 기준(L·XL)
const KIND_ORDER = ['release', 'gig', 'apply', 'curation', 'selection', 'big_venue', 'outcome', 'festival'];

function earliest(rows, getDate) {
  return rows
    .map(r => ({ r, d: getDate(r) }))
    .filter(x => DATE_RE.test(x.d))
    .reduce((best, x) => (!best || x.d < best.d ? x : best), null);
}

function signalDetail(s) {
  const label = s.program_label && s.program_label !== s.program ? s.program_label : '';   // 이름이 코드 그대로면 건너뜀
  return s.venue || label || SOURCE_LABELS[s.program] || sourceLabel(s.source) || s.program || '';
}

/**
 * 신호 중 가장 이른 발매 날짜 — 머리 띠 '첫 발매'가 프로필에 없을 때 '지금까지' 줄과 같은 값으로 채운다.
 * @param {object[]|null} timeline @returns {string} YYYY-MM-DD 또는 ''
 */
export function firstReleaseFromTimeline(timeline) {
  const rows = Array.isArray(timeline) ? timeline.filter(SIGNAL_KINDS[0].match) : [];
  return earliest(rows, dateOf)?.d || '';
}

/**
 * @param {{ timeline?: object[], outcomes?: object[], events?: object[]|null, tiers?: Map<string,string>|null }} d
 *   events = 사건 별점(event_stars) — 아직 안 받았으면 null, 그때는 tiers(공연장 크기)로 첫 큰 무대를 대신 찾음
 * @returns {{key:string, label:string, date:string, detail:string}[]} 날짜순, 최대 8개
 */
export function storyPoints({ timeline = [], outcomes = [], events = [], tiers = null } = {}) {
  const sigs = Array.isArray(timeline) ? timeline : [];
  const evs = Array.isArray(events) ? events : [];
  const points = [];
  for (const k of SIGNAL_KINDS) {
    const hit = earliest(sigs.filter(k.match), dateOf);
    if (hit) points.push({ key: k.key, label: k.label, date: hit.d, detail: signalDetail(hit.r) });
  }
  for (const k of EVENT_KINDS) {
    const hit = earliest(evs.filter(e => e.kind === k.kind), dateOf);
    if (hit) points.push({ key: k.key, label: k.label, date: hit.d, detail: String(hit.r.detail || '') });
  }
  if (!Array.isArray(events) && tiers) {
    const hit = earliest(sigs.filter(s => s.branch === '공연' && BIG_TIERS.has(tiers.get(s.venue))), dateOf);
    if (hit) points.push({ key: 'big_venue', label: '첫 큰 무대', date: hit.d, detail: String(hit.r.venue || '') });
  }
  const counted = (Array.isArray(outcomes) ? outcomes : []).filter(o => o.counted !== false);
  const firstOutcome = earliest(counted, o => String(o.announced_date || '').slice(0, 10));
  if (firstOutcome) points.push({ key: 'outcome', label: '첫 수상·선정', date: firstOutcome.d, detail: String(firstOutcome.r.program_label || '') });
  return points
    .sort((a, b) => a.date.localeCompare(b.date) || KIND_ORDER.indexOf(a.key) - KIND_ORDER.indexOf(b.key))
    .slice(0, STORY_MAX);
}

/** 개요 탭 '지금까지' — 점이 2개 미만이면 그리지 않음 */
export function storyHtml(points, teamKey) {
  const list = Array.isArray(points) ? points : [];
  if (list.length < STORY_MIN) return '';
  const href = `#/team/${encodeURIComponent(teamKey)}/events`;
  const items = list.map(p => `
        <li><a class="story-pt is-${escapeHtml(p.key)}" href="${href}" title="${escapeHtml([p.label, p.date, p.detail].filter(Boolean).join(' · '))}">
          <span class="story-dot" aria-hidden="true"></span>
          <span class="story-label">${escapeHtml(p.label)}</span>
          <span class="story-date">${escapeHtml(p.date.slice(0, 7).replace('-', '.'))}</span>
        </a></li>`).join('');
  return `
    <section class="block team-story" aria-label="지금까지">
      <div class="block-head"><h2>지금까지</h2><a class="block-meta" href="${href}">사건 모두 보기 →</a></div>
      <ol class="story-line">${items}</ol>
    </section>`;
}

/**
 * 공연 탭 '최근 공연' 줄 — 같은 날 같은 공연장은 한 줄로 합침(출처 중 KOPIS 가 있으면 KOPIS 꼬리표).
 * @param {object[]} timeline 팀 신호
 * @param {Map<string,string>|null} cities 공연장 → 도시
 * @param {{asOf?: string, n?: number}} [opts]
 */
export function recentGigRows(timeline, cities, { asOf = '', n = RECENT_GIGS_MAX } = {}) {
  const byKey = new Map();
  for (const s of (Array.isArray(timeline) ? timeline : [])) {
    const date = dateOf(s);
    if (s?.branch !== '공연' || !DATE_RE.test(date) || (asOf && date > asOf)) continue;
    const venue = String(s.venue || '').trim() === '공연장 미정' ? '' : String(s.venue || '').trim();
    const key = `${date}|${venue}`;
    const prev = byKey.get(key);
    const isKopis = s.source === 'kopis' || Boolean(prev?.isKopis);
    const city = (cities && venue && cities.get(venue)) || '';
    byKey.set(key, { date, venue, city, isKopis, isLocal: Boolean(city) && city !== HOME_CITY, source: prev?.source || String(s.source || '') });
  }
  return [...byKey.values()].sort((a, b) => b.date.localeCompare(a.date)).slice(0, n);
}

export function recentGigsHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return '';
  const items = list.map(r => {
    const venue = r.venue
      ? `<a class="inline-venue-link" href="#/venue/${encodeURIComponent(r.venue)}">${escapeHtml(r.venue)}</a>`
      : `<span class="muted">${escapeHtml(sourceLabel(r.source) || '공연장 모름')} · 장소 미상</span>`;
    const tags = [
      r.city ? `<span class="gig-city-chip${r.isLocal ? ' is-local' : ''}">${escapeHtml(r.city)}</span>` : '',
      r.isKopis ? '<span class="src-tag is-kopis" title="공연예술통합전산망(KOPIS)에 등록된 공연">KOPIS</span>' : '',
    ].join('');
    return `<li class="${r.isLocal ? 'is-local' : ''}"><span class="rg-date">${escapeHtml(r.date.slice(2).replaceAll('-', '.'))}</span><span class="rg-venue">${venue}</span><span class="rg-tags">${tags}</span></li>`;
  }).join('');
  return `<ul class="gig-recent-list">${items}</ul>`;
}

/** 새로 붙인 출처 줄(발매 신보 · 응모 · KOPIS) — 사건 탭에서 '참고' 대신 '검증 대기'라고 그대로 보여 줌 */
export function isFreshSourceRow(s) {
  return Boolean(s) && (s.branch === '발매' || isApplicant(s) || s.source === 'kopis');
}

/** 사건 탭 신호 줄의 출처 꼬리표 — 응모는 '응모', 나머지는 출처 이름(줄 이름과 같으면 생략) */
export function signalTagHtml(s) {
  if (!s) return '';
  if (isApplicant(s)) return '<span class="src-tag is-apply" title="응모만 한 기록 — 선정은 아님">응모</span>';
  const label = sourceLabel(s.source);
  if (!label || label === s.baseName) return '';
  return `<span class="src-tag${s.source === 'kopis' ? ' is-kopis' : ''}">${escapeHtml(label)}</span>`;
}
