/**
 * 팀 비교 그래프 칸 (views/compare.js 가 부름) — Chartmetric 'Artist Comparison Pro' 구성을 우리 기록으로.
 *  탭: '팀 비교'(여러 팀 한 지표) · '한 팀 깊게'(한 팀 여러 지표 = 아티스트 인사이트)
 *  조절 줄(한 줄, 그래프 위): 지표 · 사건 표시(종류 체크 + 사건 뒤 28일) · 값 방식 123|+/-|% · 기간
 *  그래프 1 '시간에 따른 팀 흐름'(꺾은선) · 그래프 2 '지표로 팀 자리 보기'(산점도 네 구역) — 각각 CSV·전체 화면
 * 고른 값은 주소(#/compare?teams=…&m=…&p=…)에 남는다 (compare_series.compareOptsQs). 계산은 compare_series.js, 그림은 components/compare_chart.js.
 */
import { appState } from '../state.js';
import { compareHash } from '../compare_list.js';
import {
  EVENT_TYPES, METRICS, PERIODS, SCATTER_METRICS, VALUE_MODES,
  buildMetricSeries, buildTeamSeries, compareOptsQs, earliestDate, eventMarkers, lineCsv, quadrants,
  scatterCsv, scatterValue, teamStyle, weekGrid,
} from '../compare_series.js';
import { mountLineChart, mountScatter } from '../components/compare_chart.js';
import { eventsSummarySentence } from '../insight_text.js';
import { downloadBlob, escapeHtml } from '../util.js';

const FULL_PAD = 220;
const RESIZE_MS = 150;
let resizeHandler = null;

const metricOf = id => METRICS.find(m => m.id === id) || METRICS[0];
const periodOf = id => PERIODS.find(p => p.id === id) || PERIODS[2];
const modeOf = id => VALUE_MODES.find(v => v.id === id) || VALUE_MODES[0];
const scatterOf = id => SCATTER_METRICS.find(m => m.id === id) || SCATTER_METRICS[0];

function seg(name, items, cur, label) {
  return `<div class="cmp-seg" role="group" aria-label="${escapeHtml(label)}">
    ${items.map(it => `<button type="button" class="cmp-seg-btn${it.id === cur ? ' is-active' : ''}" data-${name}="${it.id}" aria-pressed="${it.id === cur}"${it.title ? ` title="${escapeHtml(it.title)}"` : ''}>${escapeHtml(it.label)}</button>`).join('')}
  </div>`;
}

function select(id, label, items, cur) {
  return `<label class="cmp-ctl"><span class="small muted">${escapeHtml(label)}</span>
    <select id="${id}" class="input cmp-select">${items.map(it => `<option value="${escapeHtml(it.id)}"${it.id === cur ? ' selected' : ''}>${escapeHtml(it.label)}</option>`).join('')}</select></label>`;
}

function eventsMenu(opts) {
  const n = opts.events.length;
  return `<details class="cmp-ev-menu">
    <summary class="btn btn-sm">사건 표시${n ? ` · ${n}종류` : ' 꺼짐'}</summary>
    <div class="cmp-ev-pop" role="group" aria-label="x축에 표시할 사건 종류">
      ${EVENT_TYPES.map(t => `<label class="cmp-check"><input type="checkbox" data-ev="${t.id}"${opts.events.includes(t.id) ? ' checked' : ''}> ${escapeHtml(t.label)}</label>`).join('')}
      <hr>
      <label class="cmp-check cmp-switch"><input type="checkbox" role="switch" data-after${opts.after ? ' checked' : ''}> 사건 뒤 28일 보기</label>
      <p class="small muted">큰 사건 뒤 28일 동안 공연·언급이 얼마나 늘었는지 팀마다 한 줄로 보여 줘요.</p>
    </div>
  </details>`;
}

function controlsHtml(opts, insight) {
  const metricCtl = insight ? '' : select('cmpMetric', '지표', METRICS, opts.metric);
  return `<div class="cmp-controls" role="toolbar" aria-label="그래프 조절">
    ${metricCtl}
    <div class="cmp-ctl"><span class="small muted">사건</span>${eventsMenu(opts)}</div>
    <div class="cmp-ctl"><span class="small muted">값</span>${seg('mode', VALUE_MODES, opts.mode, '값 방식')}</div>
    <div class="cmp-ctl"><span class="small muted">기간</span>${seg('period', PERIODS, opts.period, '기간')}</div>
  </div>`;
}

function cardHead(title, sub, id) {
  return `<div class="cmp-card-head">
    <div><h2 class="cmp-card-title">${escapeHtml(title)}</h2><p class="small muted cmp-card-sub">${escapeHtml(sub)}</p></div>
    <div class="cmp-card-btns">
      <button type="button" class="btn btn-sm" data-csv="${id}">CSV 내려받기</button>
      <button type="button" class="btn btn-sm" data-full="${id}" aria-pressed="false">전체 화면</button>
    </div>
  </div>`;
}

function keySvg(s) {
  return `<svg class="cmp-key cmp-s${s.slot}" width="18" height="8" aria-hidden="true"><line x1="1" x2="17" y1="4" y2="4"${s.dashed ? ' stroke-dasharray="4 2"' : ''}></line></svg>`;
}

function legendHtml(series, linkTeams) {
  if (series.length < 2) return '';
  return `<ul class="cmp-legend" aria-label="범례">${series.map(s => `<li>${keySvg(s)}${linkTeams
    ? `<a href="#/team/${encodeURIComponent(s.key)}">${escapeHtml(s.name)}</a>` : escapeHtml(s.name)}</li>`).join('')}</ul>`;
}

const hasWindow = ev => ev && Number.isFinite(ev.gigs_before) && Number.isFinite(ev.gigs_after);

function eventListHtml(markers) {
  const total = markers.reduce((s, mk) => s + mk.items.length, 0);
  if (!total) return '';
  const item = it => `<span class="cmp-ev-item"><a href="#/team/${encodeURIComponent(it.teamKey)}">${escapeHtml(it.teamName)}</a> ${escapeHtml(it.label)} <span class="muted">${escapeHtml(it.date)}</span>${hasWindow(it.ev)
    ? ` <span class="muted small">· 28일 전→뒤 공연 ${it.ev.gigs_before}→${it.ev.gigs_after}건</span>` : ''}</span>`;
  const rows = markers.map(mk => `<li><span class="cmp-ev-n">${mk.n}</span><span class="cmp-ev-items">${mk.items.map(item).join('')}</span></li>`).join('');
  return `<details class="cmp-ev-list"><summary class="small">x축 사건 ${total}건 목록 (번호 = 그래프 표식)</summary><ol>${rows}</ol></details>`;
}

function afterHtml(teams, asOf) {
  const lines = teams.map(t => ({ t, s: eventsSummarySentence(t.events || [], asOf) }));
  return `<div class="cmp-after"><h3 class="small">사건 뒤 28일</h3><ul>${lines.map(({ t, s }) => `<li><a href="#/team/${encodeURIComponent(t.key)}">${escapeHtml(t.name)}</a> <span class="small${s ? '' : ' muted'}">${escapeHtml(s || '28일이 다 지난 큰 사건이 아직 없어요')}</span></li>`).join('')}</ul></div>`;
}

/** 꺾은선이 비었는지: 기록이 하나도 없으면 '기록 없음', % 에서 모두 null 이면 '첫날 0' */
function emptyReason(series, mode) {
  if (series.flatMap(s => s.raw).every(v => !v)) return '이 기간엔 기록이 없어요.';
  if (mode === 'pct' && series.flatMap(s => s.values).every(v => v === null)) {
    return '기간 첫날 값이 0이라 %로는 못 봐요 — 123이나 +/-로 보세요.';
  }
  return '';
}

function withSlot(markers, series) {
  return markers.map(mk => (mk.items.length === 1
    ? { ...mk, slot: series.find(s => s.key === mk.items[0].teamKey)?.slot } : mk));
}

function saveCsv(text, name) {
  downloadBlob(new Blob([`﻿${text}`], { type: 'text/csv;charset=utf-8' }), name.replace(/[\\/:*?"<>|]+/g, '_'));
}

function insightPickHtml(teams, one, opts) {
  return `<div class="cmp-controls cmp-controls-sub">
    ${select('cmpOne', '팀', teams.map(t => ({ id: t.key, label: t.name })), one.key)}
    <div class="cmp-ctl" role="group" aria-label="같이 볼 지표"><span class="small muted">지표 (여러 개)</span>
      <span class="cmp-checks">${METRICS.map(m => `<label class="cmp-check"><input type="checkbox" data-im="${m.id}"${opts.im.includes(m.id) ? ' checked' : ''}> ${escapeHtml(m.label)}</label>`).join('')}</span>
    </div>
  </div>`;
}

/**
 * @param {HTMLElement} host
 * @param {{ teams: Array<{key: string, name: string, signals: object[], events: object[], firstRelease: string, score: number|null, fans: number|null}>,
 *           keys: string[], asOf: string, opts: object }} ctx
 */
export function renderCompareGraphs(host, ctx) {
  let opts = { ...ctx.opts };
  const { teams, asOf } = ctx;
  const styles = new Map(teams.map((t, i) => [t.key, teamStyle(i)]));
  const draws = [];

  const saveOpts = (next) => {
    opts = next;
    appState.compareQs = compareOptsQs(opts);
    window.history.replaceState(null, '', compareHash(ctx.keys, appState.compareQs));
    paint();
  };

  function lineCard(insight) {
    const one = insight ? (teams.find(t => t.key === opts.one) || teams[0]) : null;
    const weeks = weekGrid(asOf, opts.period, earliestDate(insight ? [one.signals] : teams.map(t => t.signals)));
    const series = insight
      ? buildMetricSeries(one, { metrics: opts.im, mode: opts.mode, weeks })
      : buildTeamSeries(teams, { metric: opts.metric, mode: opts.mode, weeks });
    const markers = withSlot(eventMarkers(insight ? [one] : teams, opts.events, weeks), insight ? [] : series);
    const title = insight ? `${one.name} — 지표 여러 개` : '시간에 따른 팀 흐름';
    const sub = `${insight ? '고른 지표' : metricOf(opts.metric).label} · ${periodOf(opts.period).label} · ${modeOf(opts.mode).title} · 기준 ${asOf}`;
    const empty = emptyReason(series, opts.mode);
    const html = `<section class="card cmp-card" id="cmpLineCard" aria-label="${escapeHtml(title)}">
      ${cardHead(title, sub, 'line')}
      ${insight ? insightPickHtml(teams, one, opts) : ''}
      ${legendHtml(series, !insight)}
      ${empty ? `<p class="notice cmp-empty">${escapeHtml(empty)}</p>` : '<div class="cmp-chart" id="cmpLineChart"></div>'}
      ${eventListHtml(markers)}
      ${opts.after ? afterHtml(insight ? [one] : teams, asOf) : ''}
    </section>`;
    const draw = (full) => {
      const el = host.querySelector('#cmpLineChart');
      if (el) mountLineChart(el, { weeks, series, markers, mode: opts.mode, title, height: full ? window.innerHeight - FULL_PAD : 0 });
    };
    const csv = () => saveCsv(lineCsv(weeks, series), `팀비교_${insight ? one.name : metricOf(opts.metric).short}_${periodOf(opts.period).label}_${asOf}.csv`);
    return { html, draw, csv };
  }

  function scatterCard() {
    const ym = scatterOf(opts.sy);
    const xm = scatterOf(opts.sx);
    const q = quadrants(teams.map(t => ({ key: t.key, name: t.name, y: scatterValue(t, ym.id, asOf), x: scatterValue(t, xm.id, asOf) })), xm.id, ym.id);
    const title = '지표로 팀 자리 보기';
    const missing = q.missing.length ? `<p class="small muted">값이 없어 점이 없는 팀: ${q.missing.map(p => escapeHtml(p.name)).join(', ')}</p>` : '';
    const html = `<section class="card cmp-card" id="cmpScatterCard" aria-label="${title}">
      ${cardHead(title, `세로 = ${ym.label} · 가로 = ${xm.label} · 점선 = 고른 팀들의 가운데값 · 기준 ${asOf}`, 'scatter')}
      <div class="cmp-controls cmp-controls-sub">
        ${select('cmpSy', '세로축 지표', SCATTER_METRICS, ym.id)}
        ${select('cmpSx', '가로축 보조 지표', SCATTER_METRICS, xm.id)}
      </div>
      ${q.points.length ? '<div class="cmp-chart" id="cmpScatterChart"></div>' : '<p class="notice cmp-empty">이 지표로는 기록이 없어요.</p>'}
      ${missing}
    </section>`;
    const draw = (full) => {
      const el = host.querySelector('#cmpScatterChart');
      if (el) mountScatter(el, { q, styles, xLabel: xm.label, yLabel: ym.label, title, height: full ? window.innerHeight - FULL_PAD : 0 });
    };
    const csv = () => saveCsv(scatterCsv(q, xm.label, ym.label), `팀자리_${ym.short}_${xm.short}_${asOf}.csv`);
    return { html, draw, csv };
  }

  function paint() {
    const insight = opts.tab === 'insight';
    const line = lineCard(insight);
    const scatter = insight ? null : scatterCard();
    document.body.classList.remove('cmp-full-open');
    host.innerHTML = `
      <nav class="v2-tabs cmp-tabs" role="tablist" aria-label="비교 방식">
        <button type="button" role="tab" class="v2-tab${insight ? '' : ' is-active'}" aria-selected="${!insight}" data-tab="compare"><span>팀 비교</span></button>
        <button type="button" role="tab" class="v2-tab${insight ? ' is-active' : ''}" aria-selected="${insight}" data-tab="insight"><span>한 팀 깊게</span></button>
      </nav>
      ${controlsHtml(opts, insight)}
      <div class="cmp-viz">${line.html}${scatter ? scatter.html : ''}</div>`;
    draws.length = 0;
    draws.push({ id: 'line', card: '#cmpLineCard', ...line });
    if (scatter) draws.push({ id: 'scatter', card: '#cmpScatterCard', ...scatter });
    draws.forEach(d => d.draw(false));
  }

  function toggleFull(d, btn) {
    const card = d && host.querySelector(d.card);
    if (!card) return;
    const on = !card.classList.contains('is-full');
    card.classList.toggle('is-full', on);
    document.body.classList.toggle('cmp-full-open', on);
    btn.setAttribute('aria-pressed', String(on));
    btn.textContent = on ? '전체 화면 닫기' : '전체 화면';
    d.draw(on);
    if (!on) return;
    btn.focus();
    const close = (e) => {
      if (e.key !== 'Escape') return;
      document.removeEventListener('keydown', close);
      if (card.isConnected && card.classList.contains('is-full')) toggleFull(d, btn);
    };
    document.addEventListener('keydown', close);
  }

  host.addEventListener('click', (e) => {
    const t = e.target.closest('[data-tab],[data-mode],[data-period],[data-csv],[data-full]');
    if (!t) return;
    if (t.dataset.tab) saveOpts({ ...opts, tab: t.dataset.tab });
    else if (t.dataset.mode) saveOpts({ ...opts, mode: t.dataset.mode });
    else if (t.dataset.period) saveOpts({ ...opts, period: t.dataset.period });
    else if (t.dataset.csv) draws.find(d => d.id === t.dataset.csv)?.csv();
    else if (t.dataset.full) toggleFull(draws.find(d => d.id === t.dataset.full), t);
  });
  host.addEventListener('change', (e) => {
    const t = e.target;
    const reopenMenu = () => host.querySelector('.cmp-ev-menu')?.setAttribute('open', '');
    if (t.id === 'cmpMetric') saveOpts({ ...opts, metric: t.value });
    else if (t.id === 'cmpSy') saveOpts({ ...opts, sy: t.value });
    else if (t.id === 'cmpSx') saveOpts({ ...opts, sx: t.value });
    else if (t.id === 'cmpOne') saveOpts({ ...opts, one: t.value });
    else if (t.dataset.ev) {
      saveOpts({ ...opts, events: [...host.querySelectorAll('[data-ev]')].filter(x => x.checked).map(x => x.dataset.ev) });
      reopenMenu();
    } else if (t.hasAttribute('data-after')) {
      saveOpts({ ...opts, after: t.checked });
      reopenMenu();
    } else if (t.dataset.im) {
      const on = [...host.querySelectorAll('[data-im]')].filter(x => x.checked).map(x => x.dataset.im);
      if (on.length) saveOpts({ ...opts, im: on });
      else t.checked = true;   // 지표는 하나는 남김
    }
  });

  if (resizeHandler) window.removeEventListener('resize', resizeHandler);
  let timer = 0;
  resizeHandler = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (!host.isConnected) {
        window.removeEventListener('resize', resizeHandler);
        resizeHandler = null;
        return;
      }
      draws.forEach(d => d.draw(Boolean(host.querySelector(`${d.card}.is-full`))));
    }, RESIZE_MS);
  };
  window.addEventListener('resize', resizeHandler);
  paint();
}
