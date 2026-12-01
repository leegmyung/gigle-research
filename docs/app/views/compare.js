/**
 * 팀 비교 #/compare?teams=a,b,c&m=…&p=… — Chartmetric 'Artist Comparison Pro' 처럼 (2026-12-01 디벨롭).
 *  맨 위: 고른 팀 칩(색 열쇠·사진·이름 링크·기록 시작·×) + 팀 찾아 더하기(최대 10팀) + 내 목록에 담기·링크 복사
 *  그래프: views/compare_graphs.js — 탭(팀 비교 | 한 팀 깊게) · 조절 줄 · 꺾은선(사건 표식) · 산점도(네 구역)
 *  나란히 보기(아래 표): 단계 · 핵심 숫자 4개(팀 머리와 같은 정의) · 신호 갈래 · 점수 근거 · 최근 4주 움직임 · 큰 사건 · 첫 발매·장르·지역.
 *  숫자 줄은 가장 큰 값에 ■. 팀 고르기는 팀 목록·차트·미리보기·팀 페이지의 '＋ 비교'와 이 화면의 팀 찾기.
 */
import { appState, isWatched, toggleWatch } from '../state.js';
import {
  ensureTeamCitiesLoaded, queryDiscoveryStages, queryRankChange, queryTeamDetail,
} from '../db.js';
import { loadEventStars } from '../db_team_extras.js';
import { COMPARE_MAX, compareHash, getCompareList, setCompareList } from '../compare_list.js';
import { rememberCompareName } from '../components/compare_tray.js';
import { keyStatTiles } from '../team_keystats.js';
import { eventsSummarySentence, timelineAnomaly } from '../insight_text.js';
import { searchTeams } from '../search_index.js';
import { firstReleaseFromTimeline } from '../team_story.js';
import { dedupeSignals, parseCompareOpts, teamStyle } from '../compare_series.js';
import { renderCompareGraphs } from './compare_graphs.js';
import {
  avatarHtml, emitToast, escapeHtml, fmtInt, genreConfidenceBadgeHtml, naCell, plainWhyLine, playButtonHtml,
  renderEmptyState, stageBadgeHtml, wireAvatarFallbacks,
} from '../ui.js';
import { cityChipNote, isLocalBase } from '../team_base.js';

const TOP_EVENTS = 3;
const SEARCH_LIMIT = 6;
const CMP_LABEL_W = 150;   // 나란히 보기 첫 칸(고정) 폭 — css/compare.css 와 같게
const CMP_COL_W = 180;     // 팀 한 칸 폭 (10팀이면 가로로 밀어 봄)

async function loadTeam(key, ctx) {
  const d = await queryTeamDetail(key).catch(() => null);
  if (!d || (!d.profile && !d.scored && !(d.timeline || []).length)) return { key, missing: true };
  const name = d.scored?.display_name || d.profile?.display_name || key;
  rememberCompareName(key, name);
  const rc = ctx.rank?.byTeam?.get(key) || null;
  const events = ctx.events?.get(key) || [];
  const stage = ctx.stages?.byTeam?.get(key) || null;
  const fr = d.profile?.first_release || appState.firstReleaseByTeam.get(key) || stage?.first_release
    || firstReleaseFromTimeline(d.timeline);   // 팀 페이지 머리 띠와 같은 보충 (2026-12-01)
  return {
    key,
    name,
    d,
    signals: dedupeSignals(d.timeline || [], ctx.asOf),   // 그래프용 (겹친 출처 뺌)
    events,
    firstRelease: /^\d{4}-\d{2}-\d{2}/.test(String(fr)) ? String(fr).slice(0, 10) : '',
    score: d.scored?.score ?? null,
    fans: d.profile?.fan_count ?? null,
    stage,
    rc,
    tiles: keyStatTiles({ scored: d.scored, rank: rc?.rank ?? null, weekChange: rc?.week_change ?? 0, videos: d.videos || [] }),
    anomaly: timelineAnomaly(d.timeline || [], ctx.asOf),
    eventsLine: eventsSummarySentence(events, ctx.asOf),
    topEvents: events.filter(e => e.date <= ctx.asOf)
      .sort((a, b) => (b.stars - a.stars) || b.date.localeCompare(a.date)).slice(0, TOP_EVENTS),
    city: appState.teamCitiesByTeam.get(key)?.home_city || rc?.home_city || '',
    cityInfo: appState.teamCitiesByTeam.get(key) || null,   // 활동 도시 칩 설명 (team_base.cityChipNote)
  };
}

function numOf(v) {
  if (v === null || v === undefined) return null;
  const n = Number(String(v).split('/')[0]);
  return Number.isFinite(n) ? n : null;
}

/** 숫자 줄: 가장 큰 값(2팀 이상이 값을 가지고 모두 같지 않을 때만) */
function bestIndex(values) {
  const nums = values.map(numOf);
  const have = nums.filter(n => n !== null);
  if (have.length < 2) return -1;
  const max = Math.max(...have);
  if (have.every(n => n === max)) return -1;
  return nums.indexOf(max);
}

function rowHtml(label, cells, opts = {}) {
  const best = opts.values ? bestIndex(opts.values) : -1;
  return `<tr>
    <th scope="row" class="cmp-label">${escapeHtml(label)}</th>
    ${cells.map((c, i) => `<td class="${i === best ? 'is-best' : ''}">${c}${i === best ? '<span class="cmp-best" title="이 줄에서 가장 큼">■<span class="sr-visually-hidden"> 가장 큼</span></span>' : ''}</td>`).join('')}
  </tr>`;
}

function headCell(t) {
  if (t.missing) {
    return `<th scope="col" class="cmp-team">
      <span class="small muted">'${escapeHtml(t.key)}' 기록 없음</span>
      <span class="cmp-head-btns"><button type="button" class="btn btn-sm" data-cmp-remove="${escapeHtml(t.key)}">빼기</button></span></th>`;
  }
  const genre = t.d.scored?.primary_genre || t.d.profile?.primary_genre || '';
  return `<th scope="col" class="cmp-team">
    ${avatarHtml(t.key, t.name, 56, { shape: 'rounded', genre })}
    <a class="cmp-name" href="#/team/${encodeURIComponent(t.key)}">${escapeHtml(t.name)}</a>
    <span class="cmp-head-btns">
      ${playButtonHtml(t.key, t.name, { variant: 'icon' })}
      <button type="button" class="btn btn-sm" data-cmp-remove="${escapeHtml(t.key)}" aria-label="${escapeHtml(t.name)} 비교에서 빼기">빼기</button>
    </span>
  </th>`;
}

function eventsCell(t) {
  if (!t.topEvents.length) return naCell('별점을 매길 사건이 아직 없어요', { label: '—' });
  const items = t.topEvents.map(e => `<li><span class="cmp-stars" aria-label="별 ${e.stars}개">${'★'.repeat(e.stars)}</span> ${escapeHtml(e.kind_label)} <span class="muted small">${escapeHtml(e.date)}</span></li>`).join('');
  return `<ul class="cmp-events">${items}</ul>${t.eventsLine ? `<p class="small muted cmp-note">${escapeHtml(t.eventsLine)}</p>` : ''}`;
}

const NO_SCORE = () => naCell('후보 점수 계산에 들지 않은 팀이에요', { label: '—' });

function tableHtml(teams) {
  const ok = teams.filter(t => !t.missing);
  const cells = fn => teams.map(t => (t.missing ? '' : fn(t)));
  const rows = [
    rowHtml('발굴 단계', cells(x => (x.stage ? stageBadgeHtml(x.stage.stage, { short: true }) : naCell('발굴 단계를 계산하지 않은 팀이에요', { label: '—' })))),
  ];
  (ok[0]?.tiles || []).forEach((tile0, ti) => {
    rows.push(rowHtml(tile0.label, cells(x => {
      const tile = x.tiles[ti];
      const v = tile.value === null ? naCell(tile.tip, { label: '—' }) : `<strong class="cmp-num">${escapeHtml(tile.value)}</strong>`;
      return `${v}<span class="cmp-sub">${escapeHtml(tile.sub)}</span>`;
    }), { values: teams.map(t => (t.missing ? null : t.tiles[ti].value)) }));
  });
  rows.push(rowHtml('신호 종류', cells(x => (x.d.scored ? `<strong class="cmp-num">${fmtInt(x.d.scored.n_branch)}/4</strong>` : NO_SCORE())),
    { values: teams.map(t => (t.missing ? null : t.d.scored?.n_branch ?? null)) }));
  rows.push(rowHtml('점수 근거', cells(x => (x.d.scored ? `<span class="small">${escapeHtml(plainWhyLine(x.d.scored))}</span>` : NO_SCORE()))));
  rows.push(rowHtml('최근 4주 움직임', cells(x => (x.anomaly
    ? `<span class="cmp-anom cmp-anom-${escapeHtml(x.anomaly.kind)}">${escapeHtml(x.anomaly.text)}</span>`
    : '<span class="small muted">평소 수준</span>'))));
  rows.push(rowHtml('큰 사건 (별 많은 순)', cells(eventsCell)));
  rows.push(rowHtml('첫 발매', cells(x => {
    const fr = x.firstRelease;
    return fr ? escapeHtml(fr) : naCell('첫 발매 기록이 없어요', { label: '—' });
  })));
  rows.push(rowHtml('장르', cells(x => {
    const g = x.d.scored?.primary_genre || x.d.profile?.primary_genre || '';
    return g && g !== '미분류' ? `${escapeHtml(g)}${genreConfidenceBadgeHtml(x.key)}` : naCell('장르를 아직 몰라요', { label: '—' });
  })));
  rows.push(rowHtml('활동 지역', cells(x => (x.city
    ? `<span class="cmp-city-chip${isLocalBase(x.cityInfo) ? ' is-local' : ''}">${escapeHtml(x.city)}</span>${cityChipNote(x.cityInfo) ? ` <span class="small muted">${escapeHtml(cityChipNote(x.cityInfo))}</span>` : ''}`
    : naCell('공연 도시 기록이 없어요', { label: '—' })))));
  return `
    <div class="table-wrap cmp-wrap">
      <table class="data-table cmp-table" aria-label="팀 나란히 비교" style="min-width:${CMP_LABEL_W + teams.length * CMP_COL_W}px">
        <thead><tr><th scope="col" class="cmp-label"><span class="sr-visually-hidden">항목</span></th>${teams.map(headCell).join('')}</tr></thead>
        <tbody>${rows.join('')}</tbody>
      </table>
    </div>`;
}

function pickerHtml(keys) {
  if (keys.length >= COMPARE_MAX) return `<p class="small muted cmp-picker">비교는 ${COMPARE_MAX}팀까지 — 하나를 빼면 더 담을 수 있어요.</p>`;
  return `
    <div class="cmp-picker">
      <label class="small" for="cmpSearch">팀 더하기</label>
      <input id="cmpSearch" type="search" class="input" placeholder="팀 이름으로 찾기" autocomplete="off" aria-controls="cmpSearchList">
      <ul id="cmpSearchList" class="cmp-search-list" aria-label="찾은 팀"></ul>
    </div>`;
}

function setKeys(keys) {
  setCompareList(keys);
  appState.compareKeys = keys;
  const next = compareHash(keys, appState.compareQs || '');
  if (window.location.hash !== next) window.location.hash = next;
}

/** 고른 팀 칩: 그래프 색 열쇠 · 사진 · 이름(팀 페이지) · 기록 시작 해 · × */
function chipsHtml(teams) {
  let ci = 0;
  const chip = (t) => {
    if (t.missing) {
      return `<li class="cmp-chip is-missing"><span class="small muted">'${escapeHtml(t.key)}' 기록 없음</span>
        <button type="button" class="cmp-chip-x" data-cmp-remove="${escapeHtml(t.key)}" aria-label="${escapeHtml(t.key)} 비교에서 빼기">×</button></li>`;
    }
    const st = teamStyle(ci);
    ci += 1;
    const genre = t.d.scored?.primary_genre || t.d.profile?.primary_genre || '';
    const since = t.signals[0]?.date ? `${t.signals[0].date.slice(0, 4)}년부터` : '기록 없음';
    return `<li class="cmp-chip">
      <svg class="cmp-key cmp-s${st.slot}" width="14" height="8" aria-hidden="true"><line x1="1" x2="13" y1="4" y2="4"${st.dashed ? ' stroke-dasharray="3 2"' : ''}></line></svg>
      ${avatarHtml(t.key, t.name, 24, { shape: 'circle', genre })}
      <a href="#/team/${encodeURIComponent(t.key)}">${escapeHtml(t.name)}</a>
      <span class="small muted">${escapeHtml(since)}</span>
      <button type="button" class="cmp-chip-x" data-cmp-remove="${escapeHtml(t.key)}" aria-label="${escapeHtml(t.name)} 비교에서 빼기" title="비교에서 빼기">×</button>
    </li>`;
  };
  return `<ul class="cmp-chips cmp-viz" aria-label="비교하는 팀">${teams.map(chip).join('')}</ul>`;
}

function saveAllToMine(teams) {
  const todo = teams.filter(t => !t.missing && !isWatched(t.key));
  todo.forEach(t => toggleWatch(t.key, t.name));
  emitToast(todo.length ? `내 목록에 ${todo.length}팀 담았어요` : '모두 이미 내 목록에 있어요');
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(window.location.href);
    emitToast('이 비교 화면 링크를 복사했어요 — 지표·기간도 그대로 열려요');
  } catch (_) {
    emitToast('링크를 복사하지 못했어요 — 주소창의 주소를 직접 복사해 주세요');
  }
}

function wirePicker(root, keys) {
  const input = root.querySelector('#cmpSearch');
  const list = root.querySelector('#cmpSearchList');
  if (!input || !list) return;
  input.addEventListener('input', () => {
    const q = input.value.trim();
    if (!q) {
      list.innerHTML = '';
      return;
    }
    const hits = searchTeams(q, null, SEARCH_LIMIT + keys.length).items
      .filter(it => !keys.includes(it.t.team_key)).slice(0, SEARCH_LIMIT);
    list.innerHTML = hits.length
      ? hits.map(({ t, rank }) => `<li><button type="button" class="cmp-pick" data-cmp-add="${escapeHtml(t.team_key)}">${avatarHtml(t.team_key, t.display_name, 22, { shape: 'circle', genre: t.primary_genre })}<span>${escapeHtml(t.display_name)}</span>${rank ? `<span class="muted small">#${fmtInt(rank)}</span>` : ''}</button></li>`).join('')
      : '<li class="small muted">찾은 팀 없음</li>';
    wireAvatarFallbacks(list);
  });
  list.addEventListener('click', (e) => {
    const b = e.target.closest('[data-cmp-add]');
    if (b) setKeys([...keys, b.dataset.cmpAdd].slice(0, COMPARE_MAX));
  });
}

/** @param {HTMLElement} root */
export async function renderCompareView(root) {
  // 주소에 팀이 있으면 주소가 우선(공유 링크), 없으면 담아 둔 목록
  const fromUrl = [...(appState.compareKeys || [])];
  const keys = fromUrl.length ? fromUrl : getCompareList();
  if (fromUrl.length) setCompareList(keys);
  else if (keys.length) {
    appState.compareKeys = keys;
    window.history.replaceState(null, '', compareHash(keys, appState.compareQs || ''));
  }
  const asOf = appState.cfg.as_of || appState.dataEnd || '2026-11-28';

  const header = `
    <div class="page-head">
      <h1 class="discover-title">팀 비교</h1>
      <p class="muted small">최대 ${COMPARE_MAX}팀의 공연·소개·발매 기록이 시간에 따라 어떻게 쌓였는지 겹쳐 보고, 아래 '나란히 보기'에서 같은 줄끼리 봐요 · 기준 ${escapeHtml(asOf)}</p>
    </div>`;

  if (!keys.length) {
    root.innerHTML = `${header}${renderEmptyState({
      message: `비교할 팀이 아직 없어요. 팀 목록·차트·미리보기·팀 페이지의 '＋ 비교'로 2~${COMPARE_MAX}팀을 담거나, 아래에서 찾아 더하세요.`,
      showReset: false,
      actionLabel: '팀 목록에서 고르기',
      actionHref: '#/teams',
    })}${pickerHtml(keys)}`;
    wirePicker(root, keys);
    return;
  }

  const [stages, rank, events] = await Promise.all([
    queryDiscoveryStages({ as_of: asOf }).catch(() => null),
    queryRankChange({ as_of: asOf }).catch(() => null),
    loadEventStars().catch(() => null),
    ensureTeamCitiesLoaded().catch(() => null),
  ]);
  const ctx = { asOf, stages, rank, events };
  const teams = await Promise.all(keys.map(k => loadTeam(k, ctx)));

  const ok = teams.filter(t => !t.missing);
  root.innerHTML = `
    ${header}
    ${chipsHtml(teams)}
    <div class="cmp-toolbar">
      ${pickerHtml(keys)}
      <span class="cmp-toolbar-btns">
        <button type="button" class="btn btn-sm" data-cmp-mine title="고른 팀을 '내 목록'(관심 팀)에 한 번에 담아요">내 목록에 모두 담기</button>
        <button type="button" class="btn btn-sm" data-cmp-copy>링크 복사</button>
        <button type="button" class="btn btn-sm" data-cmp-clear>모두 비우기</button>
      </span>
    </div>
    ${teams.length < 2 ? '<p class="notice">한 팀만 담겼어요 — 한 팀 더 담으면 겹쳐 보고 나란히 볼 수 있어요.</p>' : ''}
    ${ok.length ? '<div id="cmpGraphs" class="cmp-graphs"></div>' : ''}
    <h2 class="cmp-section-title">나란히 보기</h2>
    ${tableHtml(teams)}
    <p class="small muted place-evidence">근거: 그래프는 신호 기록(같은 날 같은 공연장·같은 날 발매는 한 번)을 주마다 쌓은 수, 사건 표식은 사건 별점과 첫 발매일. 핵심 숫자는 후보 점수·공연·매체·영상 기록, 큰 사건은 사건 별점, 최근 4주 움직임은 신호 수를 지난 24주의 4주 평균과 비교한 것.</p>`;
  wireAvatarFallbacks(root);
  wirePicker(root, keys);
  const onRemove = (e) => {
    const rm = e.target.closest('[data-cmp-remove]');
    if (rm) setKeys(keys.filter(k => k !== rm.dataset.cmpRemove));
  };
  // #viewRoot 는 화면끼리 같이 쓰므로 듣기는 이 화면 안 요소에만 단다
  root.querySelector('.cmp-chips')?.addEventListener('click', onRemove);
  root.querySelector('.cmp-wrap')?.addEventListener('click', onRemove);
  root.querySelector('[data-cmp-clear]')?.addEventListener('click', () => setKeys([]));
  root.querySelector('[data-cmp-mine]')?.addEventListener('click', () => saveAllToMine(teams));
  root.querySelector('[data-cmp-copy]')?.addEventListener('click', copyLink);
  const graphs = root.querySelector('#cmpGraphs');
  if (graphs) renderCompareGraphs(graphs, { teams: ok, keys, asOf, opts: parseCompareOpts(appState.compareQs || '') });
}
