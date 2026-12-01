/**
 * 알림 (#/alerts) — 받은 알림만 (2026-12-01 메뉴 A안 2단계, ia_audit.md 2-2 B1·B2)
 * - alerts.json 전체 · 종류 필터 · 기간(전체/7/14/30일) · 관심 팀·구독 공연장만 전환(#/alerts?mine=1) ·
 *   별 많은 순 / 종류별 묶음 보기 · 줄마다 근거 펼침
 * - 예전 두 번째 탭(저장 필터 새 팀 수 · 공연장 구독 해제 · 관심 팀 안내)은 내 목록으로 옮김 — 옛 주소 ?tab=rules 는
 *   state.js legacyToNew 가 #/mine?tab=filters 로 넘긴다.
 */
import { appState, getWatchlist, setExportContext } from '../state.js';
import { updatedLine } from '../venue_filters.js';
import { loadAlertsJson } from '../db.js';
import { loadEventStars } from '../db_team_extras.js';
import { listVenueSubs } from '../venue_subs.js';
import { isoMinusDays } from '../components/team_metrics.js';
import {
  alertMatchesVenueSub, alertRowHtml, alertsCarryStars, isImportantAlert, safeAlertType, sortAlerts, spikeSentence,
} from './today_alerts.js';
import { renderEvidenceFooterHtml } from './mine.js';
import {
  escapeHtml, fmtInt, formatAlertBaselineNote, renderActionBanner, renderEmptyState,
} from '../ui.js';

const PAGE_SIZE = 40;
const GROUP_INITIAL = 6;
const PERIOD_OPTIONS = [
  { id: 'all', label: '전체 기간', days: 0 },
  { id: '7', label: '최근 7일', days: 7 },
  { id: '14', label: '최근 14일', days: 14 },
  { id: '30', label: '최근 30일', days: 30 },
];

function parseAlertsHashParams() {
  const raw = window.location.hash || '';
  const qIdx = raw.indexOf('?');
  const p = new URLSearchParams(qIdx >= 0 ? raw.slice(qIdx + 1) : '');
  const mine = p.get('mine') === '1';
  const type = p.get('type') || 'important';   // 기본 = 중요한 것만 (docs/ux_simplify_2026-11-28.md ⑤)
  return { mine, type };
}

function syncAlertsSubHash(mineOnly) {
  const p = new URLSearchParams();
  if (mineOnly) p.set('mine', '1');
  const qs = p.toString();
  const next = qs ? `#/alerts?${qs}` : '#/alerts';
  if (window.location.hash !== next) {
    try {
      window.history.replaceState(null, '', next);
    } catch (_) {
      // ignore history errors in restricted frames
    }
  }
}

function matchesPeriod(alert, days, asOf) {
  if (!days || days <= 0) return true;
  const cut = isoMinusDays(asOf, days);
  if (!cut) return true;
  const d = String(alert.date || alert.found_on || '').slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return true;
  return d >= cut;
}

export async function renderAlertsView(root) {
  // 별점 파일(event_stars.csv)은 alerts.json 이 별점을 직접 담아 오지 않을 때만 받는다
  const alertsP = loadAlertsJson().catch(() => null);
  const [alertsData, eventStarsMap] = await Promise.all([
    alertsP,
    alertsP.then(a => (alertsCarryStars(a) ? null : loadEventStars().catch(() => null))),
  ]);

  const initial = parseAlertsHashParams();
  const allAlerts = Array.isArray(alertsData?.alerts) ? alertsData.alerts : [];
  const typesMap = alertsData?.types && typeof alertsData.types === 'object' ? alertsData.types : {};
  const asOf = alertsData?.as_of || appState.dataEnd || '2026-11-28';

  const state = {
    type: initial.type === 'all' || initial.type === 'important' || (initial.type in typesMap) ? initial.type : 'important',
    period: 'all',
    mineOnly: initial.mine,
    layout: 'flat', // 'flat' (별 많은 순) | 'grouped' (종류별 묶음)
    shownLimit: PAGE_SIZE,
    expandedGroups: new Set(),
  };

  const typeOrder = [
    ...Object.keys(typesMap),
    ...[...new Set(allAlerts.map(a => a.type))].filter(t => !(t in typesMap)),
  ];

  function getWatchAndSubSets() {
    const watchKeys = new Set(getWatchlist().map(w => w.team_key));
    const subVenues = new Set(listVenueSubs());
    return { watchKeys, subVenues };
  }

  function isMineAlert(a, watchKeys, subVenues) {
    return watchKeys.has(a.team_key) || alertMatchesVenueSub(a, subVenues);
  }

  function buildFiltered(watchKeys, subVenues) {
    const periodObj = PERIOD_OPTIONS.find(o => o.id === state.period) || PERIOD_OPTIONS[0];
    return allAlerts.filter(a => {
      if (state.type === 'important') {
        if (!isImportantAlert(a)) return false;
      } else if (state.type !== 'all' && a.type !== state.type) return false;
      if (!matchesPeriod(a, periodObj.days, asOf)) return false;
      if (state.mineOnly && !isMineAlert(a, watchKeys, subVenues)) return false;
      return true;
    });
  }

  function paint() {
    const { watchKeys, subVenues } = getWatchAndSubSets();
    const periodObj = PERIOD_OPTIONS.find(o => o.id === state.period) || PERIOD_OPTIONS[0];
    const baseByPeriodAndMine = allAlerts.filter(a => {
      if (!matchesPeriod(a, periodObj.days, asOf)) return false;
      if (state.mineOnly && !isMineAlert(a, watchKeys, subVenues)) return false;
      return true;
    });

    const typeCounts = new Map();
    for (const a of baseByPeriodAndMine) {
      typeCounts.set(a.type, (typeCounts.get(a.type) || 0) + 1);
    }

    const mineTotal = allAlerts.filter(a => isMineAlert(a, watchKeys, subVenues)).length;
    const filtered = buildFiltered(watchKeys, subVenues);
    const sorted = sortAlerts(filtered, eventStarsMap);

    setExportContext({
      csvLabel: sorted.length ? `알림 CSV 내려받기 (${fmtInt(sorted.length)}건)` : '',
      csvFilename: `crate_digger_alerts_${asOf}.csv`,
      csvHeaders: ['종류', '별점', '팀', '내용', '사건일', '발견일', '중요도'],
      csvRows: sorted.map(({ a, stars }) => [
        typesMap[a.type] || a.type_label || a.type,
        stars ?? '',
        a.name || a.team_key,
        a.text || '',
        a.date || '',
        a.found_on || '',
        a.importance ?? '',
      ]),
    });

    const periodText = alertsData?.snapshots?.before && alertsData?.as_of
      ? `${alertsData.snapshots.before} ~ ${alertsData.as_of}`
      : `기준 ${asOf}`;
    const foundTotal = Object.values(alertsData?.counts_found || {}).reduce((s, n) => s + (Number(n) || 0), 0) || allAlerts.length;
    const baselineNote = formatAlertBaselineNote(alertsData);

    const bannerHtml = renderActionBanner({
      title: '알림 센터',
      lead: alertsData
        // 보인 건수는 탭·칩에 있으니 머리엔 기간·최근 업데이트(공연장·발굴과 같은 줄)·찾은 수만 (2026-11-29 정리)
        ? `기간 <strong>${escapeHtml(periodText)}</strong>${updatedLine(alertsData) ? ` · ${escapeHtml(updatedLine(alertsData))}` : ''}`
          + `${foundTotal > allAlerts.length ? ` · 찾은 ${fmtInt(foundTotal)}건 중 종류마다 중요한 것만` : ''}${mineTotal > 0 ? ` · 내 관심·구독 관련 <strong>${fmtInt(mineTotal)}건</strong>` : ''}`
        : '알림 자료(alerts.json)를 불러오지 못했어요.',
    });

    let panelHtml = '';
    if (!alertsData) {
      panelHtml = renderEmptyState({
        title: '알림 자료를 불러오지 못했어요',
        message: '잠시 뒤 다시 시도하거나 데이터 품질 화면에서 수집 상태를 확인해 보세요.',
        showReset: false,
        actionLabel: '데이터 품질 보기',
        actionHref: '#/verify/quality',
      });
    } else {
      const typeButtons = [
        `<button type="button" class="alerts-chip${state.type === 'important' ? ' is-active' : ''}" data-alert-type="important" aria-pressed="${state.type === 'important'}" title="새 공연·이미 뜬 팀의 새 수상·선정을 뺀 발굴 신호">중요한 것 <span class="alerts-chip-n">${fmtInt(baseByPeriodAndMine.filter(isImportantAlert).length)}</span></button>`,
        `<button type="button" class="alerts-chip${state.type === 'all' ? ' is-active' : ''}" data-alert-type="all" aria-pressed="${state.type === 'all'}">전체 <span class="alerts-chip-n">${fmtInt(baseByPeriodAndMine.length)}</span></button>`,
        ...typeOrder
          .filter(t => allAlerts.some(a => a.type === t))
          .map(t => {
            const cnt = typeCounts.get(t) || 0;
            const active = state.type === t;
            return `<button type="button" class="alerts-chip${active ? ' is-active' : ''}" data-alert-type="${escapeHtml(t)}" aria-pressed="${active}">${escapeHtml(typesMap[t] || t)} <span class="alerts-chip-n">${fmtInt(cnt)}</span></button>`;
          }),
      ].join('');

      const periodButtons = PERIOD_OPTIONS.map(o => `
        <button type="button" class="btn btn-sm${state.period === o.id ? ' btn-active' : ''}" data-alert-period="${o.id}" aria-pressed="${state.period === o.id}">${escapeHtml(o.label)}</button>
      `).join('');

      const toolbarHtml = `
        <section class="block alerts-toolbar" aria-label="알림 필터">
          <div class="alerts-toolbar-row">
            <div class="alerts-filter-group">
              <span class="alerts-filter-lbl">기간</span>
              <div class="alerts-seg" role="group" aria-label="기간 선택">${periodButtons}</div>
            </div>
            <div class="alerts-filter-group">
              <button
                type="button"
                class="btn btn-sm${state.mineOnly ? ' btn-active' : ''}"
                id="btnAlertsMineOnly"
                aria-pressed="${state.mineOnly}"
              >관심 팀·구독 공연장만 (${fmtInt(mineTotal)})</button>
              <div class="alerts-seg" role="group" aria-label="보기 방식">
                <button type="button" class="btn btn-sm${state.layout === 'flat' ? ' btn-active' : ''}" data-alert-layout="flat" aria-pressed="${state.layout === 'flat'}">별 많은 순</button>
                <button type="button" class="btn btn-sm${state.layout === 'grouped' ? ' btn-active' : ''}" data-alert-layout="grouped" aria-pressed="${state.layout === 'grouped'}">종류별 묶음</button>
              </div>
            </div>
          </div>
          <div class="alerts-type-chips" role="group" aria-label="알림 종류">${typeButtons}</div>
          ${state.period !== 'all' ? `<p class="small muted alerts-period-note">사건일 기준 ${escapeHtml(isoMinusDays(asOf, periodObj.days))} 이후 알림만 표시해요.</p>` : ''}
        </section>
      `;

      let feedBodyHtml = '';
      if (!sorted.length) {
        if (state.mineOnly && watchKeys.size === 0 && subVenues.size === 0) {
          feedBodyHtml = renderEmptyState({
            title: '아직 관심 팀이나 구독 공연장이 없어요',
            message: '팀 목록에서 팀을 ☆ 담거나 공연장을 구독하면 관련 알림만 모아 볼 수 있어요.',
            showReset: false,
            actionLabel: '팀 목록 둘러보기',
            actionHref: '#/teams',
          });
        } else {
          feedBodyHtml = renderEmptyState({
            title: '조건에 맞는 알림이 없어요',
            message: '종류·기간·관심만 필터를 넓히거나 초기화해 전체 알림을 확인해 보세요.',
            showReset: false,
            actionLabel: '알림 필터 초기화',
            actionAttrs: 'id="btnResetAlertFilters"',
          });
        }
      } else if (state.layout === 'grouped' && state.type === 'all') {
        const byType = new Map();
        for (const item of sorted) {
          const t = item.a.type;
          if (!byType.has(t)) byType.set(t, []);
          byType.get(t).push(item);
        }
        const groupsHtml = typeOrder
          .filter(t => byType.has(t))
          .map(t => {
            const items = byType.get(t);
            const expanded = state.expandedGroups.has(t);
            const visible = expanded ? items : items.slice(0, GROUP_INITIAL);
            const more = items.length - visible.length;
            const isOpen = t !== 'new_gig' || state.mineOnly || items.length <= 12;
            const foundN = alertsData.counts_found?.[t];
            const capMeta = foundN !== undefined && !state.mineOnly && state.period === 'all'
              ? `보인 ${fmtInt(items.length)} / 찾은 ${fmtInt(foundN)}`
              : `${fmtInt(items.length)}건`;
            return `
              <details class="alert-group"${isOpen ? ' open' : ''}>
                <summary>
                  <span class="alert-kind-chip alert-kind-${safeAlertType(t)}">${escapeHtml(typesMap[t] || t)}</span>
                  <span class="alert-group-count small muted">${capMeta}</span>
                </summary>
                <ul class="today-alerts-list">
                  ${visible.map(item => alertRowHtml(
                    t === 'spike' ? { ...item, a: { ...item.a, text: spikeSentence(item.a) } } : item,
                    {
                      isWatch: watchKeys.has(item.a.team_key),
                      isSubVenue: alertMatchesVenueSub(item.a, subVenues),
                    },
                  )).join('')}
                </ul>
                ${more > 0 ? `<button type="button" class="btn btn-sm alert-group-more" data-alerts-group-more="${escapeHtml(t)}">${fmtInt(more)}건 더 보기</button>` : ''}
              </details>
            `;
          }).join('');
        feedBodyHtml = `
          <section class="block alerts-feed-block" aria-label="받은 알림 목록">
            <div class="block-head">
              <h2>종류별 알림</h2>
              <span class="block-meta">${fmtInt(sorted.length)}건 · 별 많은 순</span>
            </div>
            <div class="alert-groups">${groupsHtml}</div>
            <p class="today-alerts-foot muted small">줄을 누르면 근거(날짜·공연장·출처)가 펼쳐져요${baselineNote ? ` · ${escapeHtml(baselineNote)}` : ''}</p>
          </section>
        `;
      } else {
        const visible = sorted.slice(0, state.shownLimit);
        const remaining = sorted.length - visible.length;
        const activeLabel = state.type === 'all' ? '전체 알림'
          : state.type === 'important' ? '중요한 알림 (새 공연·이미 뜬 팀 소식은 위 칩에서)' : (typesMap[state.type] || state.type);
        feedBodyHtml = `
          <section class="block alerts-feed-block" aria-label="받은 알림 목록">
            <div class="block-head">
              <h2>${escapeHtml(activeLabel)}</h2>
              <span class="block-meta">표시 ${fmtInt(visible.length)} / ${fmtInt(sorted.length)}건 · 별 많은 순 → 중요도 순</span>
            </div>
            <ul class="today-alerts-list">
              ${visible.map(item => alertRowHtml(
                item.a.type === 'spike' ? { ...item, a: { ...item.a, text: spikeSentence(item.a) } } : item,
                {
                  isWatch: watchKeys.has(item.a.team_key),
                  isSubVenue: alertMatchesVenueSub(item.a, subVenues),
                  typeLabel: state.type === 'all' || state.type === 'important' ? (typesMap[item.a.type] || item.a.type_label || item.a.type) : '',
                  kindLabel: typesMap[item.a.type] || item.a.type_label || '',   // 꼬리표가 없어도(한 종류만 볼 때) 제목과 같은 앞말은 뺌
                },
              )).join('')}
            </ul>
            ${remaining > 0 ? `
              <div class="more-row" style="margin-top:12px;">
                <span>${fmtInt(visible.length)} / ${fmtInt(sorted.length)}건 표시 중</span>
                <button type="button" class="btn btn-sm" id="btnMoreAlertsFeed">${fmtInt(Math.min(PAGE_SIZE, remaining))}건 더 보기</button>
              </div>
            ` : ''}
            <p class="today-alerts-foot muted small">줄을 누르면 근거(날짜·공연장·출처)가 펼쳐져요${baselineNote ? ` · ${escapeHtml(baselineNote)}` : ''}</p>
          </section>
        `;
      }

      panelHtml = `${toolbarHtml}${feedBodyHtml}`;
    }

    root.innerHTML = `
      <div class="alerts-page" id="alertsPageRoot">
        ${bannerHtml}
        ${panelHtml}
        ${renderEvidenceFooterHtml({ extraNote: `알림 기준 ${asOf}` })}
      </div>
    `;

    // Wire feed controls
    root.querySelectorAll('[data-alert-type]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.type = btn.dataset.alertType || 'all';
        state.shownLimit = PAGE_SIZE;
        paint();
      });
    });
    root.querySelectorAll('[data-alert-period]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.period = btn.dataset.alertPeriod || 'all';
        state.shownLimit = PAGE_SIZE;
        paint();
      });
    });
    root.querySelector('#btnAlertsMineOnly')?.addEventListener('click', () => {
      state.mineOnly = !state.mineOnly;
      state.shownLimit = PAGE_SIZE;
      syncAlertsSubHash(state.mineOnly);
      paint();
    });
    root.querySelectorAll('[data-alert-layout]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.layout = btn.dataset.alertLayout === 'grouped' ? 'grouped' : 'flat';
        paint();
      });
    });
    root.querySelector('#btnMoreAlertsFeed')?.addEventListener('click', () => {
      state.shownLimit += PAGE_SIZE;
      paint();
    });
    root.querySelectorAll('[data-alerts-group-more]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.expandedGroups.add(btn.dataset.alertsGroupMore);
        paint();
      });
    });
    root.querySelector('#btnResetAlertFilters')?.addEventListener('click', () => {
      state.type = 'all';
      state.period = 'all';
      state.mineOnly = false;
      state.shownLimit = PAGE_SIZE;
      syncAlertsSubHash(false);
      paint();
    });

  }

  paint();

  const onExternalChange = () => {
    const host = root.querySelector('#alertsPageRoot');
    if (!host || !host.isConnected) {
      window.removeEventListener('app:watchlist', onExternalChange);
      window.removeEventListener('app:venue-subs', onExternalChange);
      return;
    }
    paint();
  };
  window.addEventListener('app:watchlist', onExternalChange);
  window.addEventListener('app:venue-subs', onExternalChange);
}
