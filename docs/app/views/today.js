/**
 * 홈 (#/home) — '지금 확인할 것' 브리핑 중심, 나머지는 맛보기 + '모두 보기 →' 하나 (2026-12-01 메뉴 A안 2단계, ia_audit.md)
 * 1. 지금 확인할 것 (+ 아래 '이번 주 숫자' 한 줄 · 데이터 품질 대비 한 줄 — 예전 접힘에서 옮김)
 * 2. 이번 주 볼 신인 5팀 → 팀 목록
 * 3. [처음이면] 할 일 3장 (관심 팀 추가 · 필터 저장 · 공연장 구독 — 완료 시 자동 숨김)
 * 4. 차트 맛보기: 떠오르는 5 (#/charts/rising) | 갓 데뷔 5 (#/charts/debut)
 * 5. 이번 주 다가오는 공연 5줄 → 공연 일정(#/gigs?period=week&cand=1) (home_upcoming.js)
 * 6. 내 목록 소식: 관심 팀·구독 공연장·저장한 조건 각 3줄 → 내 목록 탭 (mine_news.js)
 * 7. 근거 줄 (데이터 갱신 시각 · 검증 성적 → #/verify)
 * 예전 '알림 요약' 5줄은 알림 화면이 진짜라 홈에서 뺌(지금 확인할 것 줄마다 알림 근거 링크가 있음).
 */
import { briefHtml, briefItems, releaseWeekSql, weekReleases } from '../home_brief.js';
import { homeLayoutHtml } from '../home_layout.js';
import { SCORECARD_JSON, baselineLineHtml } from '../quality_scorecard.js';
import { loadReviewQueue } from '../review_data.js';
import {
  appState, getWatchlist, hasCustomWeights, setExportContext,
} from '../state.js';
import {
  buildNextGigByTeam, getSnapshotDiff, groupUpcomingEvents,
  loadAlertsJson, loadScoreTuningSummary, queryCandidates, queryDebutCandidates, queryRisingPreset,
  fetchJson, queryUpcomingGigs, queryWeeklyDigestExtras, runRawSql,
} from '../db.js';
import { listVenueSubs } from '../venue_subs.js';
import { querySavedNewMatches } from '../db_saved.js';
import { applySavedFilter, listSavedFilters } from '../saved_filters.js';
import {
  buildWeeklySummaryText, escapeHtml, fmtInt,
  formatNextGigText, wireAvatarFallbacks, wireSpotifyButtons,
} from '../ui.js';
import { homeUpcomingHtml, upcomingWithinDays } from '../home_upcoming.js';
import { mineNewsCardHtml, savedSlotText } from '../mine_news.js';
import { renderOnboardingStripHtml } from '../components/onboarding_cards.js';
import { renderEvidenceFooterHtml } from './mine.js';
import { homeChartRowHtml } from '../home_chart_rows.js';
import { pickWeeklyTeams, weeklyPicksHtml } from '../home_picks.js';
import { rankWhyLines, whyFacts } from '../why_rank.js';
import { updatedLine } from '../venue_filters.js';
import { seeAllHtml } from '../see_all.js';

const HEADLINE_ALERT_TYPES = [
  ['new_outcome', '새 수상·선정'],
  ['new_selection', '새 선정·지원'],
  ['blank_first_mention', '언급 전 신인 첫 언급'],
  ['stage_up', '단계 상승'],
];

function buildWeeklyOneLineHtml(alertsData, diff) {
  const counts = alertsData?.counts_found || alertsData?.counts_shown || {};
  const parts = [];
  for (const [key, fallbackLabel] of HEADLINE_ALERT_TYPES) {
    const n = Number(counts[key]) || 0;
    if (n > 0) {
      const label = alertsData?.types?.[key] || fallbackLabel;
      parts.push(`<span>${escapeHtml(label)} <strong>${fmtInt(n)}</strong></span>`);
    }
  }
  if (!parts.length && diff.newEntrants.length > 0) {
    parts.push(`<span>새 후보 <strong>${fmtInt(diff.newEntrants.length)}</strong>팀</span>`);
  }
  if (!parts.length) {
    return '<span class="muted">이번 주 집계된 주요 변동 알림이 없어요.</span>';
  }
  return parts.join('<span class="home-dot" aria-hidden="true">·</span>');
}

function buildSnapshotSublineHtml(diff, extras) {
  const bits = [];
  if (diff.newEntrants.length > 0) bits.push(`새 후보 ${fmtInt(diff.newEntrants.length)}팀`);
  const topRiser = diff.risers[0];
  if (topRiser) {
    bits.push(
      `최대 상승 <a class="inline-team-link" href="#/team/${encodeURIComponent(topRiser.team_key)}"><strong>${escapeHtml(topRiser.display_name)}</strong></a> (#${topRiser.rank_prev}→#${topRiser.rank_now})`
    );
  }
  if (extras?.signalStats?.total > 0) {
    bits.push(`최근 7일 새 신호 ${fmtInt(extras.signalStats.total)}건`);
  }
  return bits.join(' · ');
}

function renderRisingPreviewHtml(rows) {
  const top = (rows || []).slice(0, 5);
  if (!top.length) {
    return '<p class="small muted" style="margin:0;">최근 30일 상승 조건에 맞는 팀이 아직 없어요.</p>';
  }
  return `
    <ol class="home-chart-list">
      ${top.map((r, idx) => {
        const name = r.display_name || r.team_key;
        const metricBits = [];
        if (r.recent_n > 0) metricBits.push(`30일 ${fmtInt(r.recent_n)}건`);
        if (r.growth !== null && r.growth !== undefined && Number.isFinite(r.growth)) {
          metricBits.push(`${r.growth.toFixed(1)}배`);
        } else if (r.prev_n === 0 && r.recent_n > 0) {
          metricBits.push('신규 급증');
        }
        return homeChartRowHtml(idx, { team_key: r.team_key, name, genre: r.primary_genre, metric: metricBits.join(' · ') });
      }).join('')}
    </ol>
  `;
}

function renderDebutPreviewHtml(debutData) {
  const mentioned = Array.isArray(debutData?.mentioned) ? debutData.mentioned : [];
  const unmentioned = Array.isArray(debutData?.unmentioned) ? debutData.unmentioned : [];
  const top = [...mentioned, ...unmentioned].slice(0, 5);
  if (!top.length) {
    return '<p class="small muted" style="margin:0;">최근 12개월 첫 발매 신인 기록이 아직 없어요.</p>';
  }
  return `
    <ol class="home-chart-list">
      ${top.map((t, idx) => {
        const name = t.display_name || t.team_key;
        const mCnt = Array.isArray(t.mentions) ? t.mentions.length : 0;
        const metric = mCnt > 0
          ? `언급 ${fmtInt(mCnt)}곳`
          : (t.first_release ? `발매 ${String(t.first_release).slice(0, 10)}` : '언급 전');
        return homeChartRowHtml(idx, { team_key: t.team_key, name, genre: t.primary_genre, metric });
      }).join('')}
    </ol>
  `;
}

export async function renderTodayView(root) {
  const asOf = appState.cfg.as_of || appState.dataEnd || '2026-11-28';
  const [candRows, upcomingRaw, risingRows, debutData, alertsData, tuningSummary] = await Promise.all([
    queryCandidates({ limit: 300 }),
    queryUpcomingGigs({ asOf, days: 14 }),
    queryRisingPreset({ as_of: asOf }).catch(() => []),
    queryDebutCandidates({ as_of: asOf }).catch(() => null),
    loadAlertsJson().catch(() => null),
    loadScoreTuningSummary().catch(() => null),   // 근거 줄 '점수 성적' 한 줄 (같은 기준 판 나란히)
  ]);
  // 홈 화면엔 영상이 안 보이므로 영상 표(videos.csv)를 받지 않는다. 브리핑 글의 '새 무대 영상 수'는 복사할 때 채움(app.js digest)
  const extras = await queryWeeklyDigestExtras(candRows, { videos: false });

  const candRankMap = new Map();
  candRows.forEach((r, idx) => {
    candRankMap.set(r.team_key, {
      rank: idx + 1,
      score: r.score,
      display_name: r.display_name || r.team_key,
      primary_genre: r.primary_genre || '',
    });
  });
  const nextGigByTeam = buildNextGigByTeam(upcomingRaw);
  const upcomingCandEvents = groupUpcomingEvents(upcomingRaw, candRankMap).filter(ev => ev.hasCandidate);

  const top5 = candRows.slice(0, 5);
  const diff = getSnapshotDiff(candRows);
  const customW = hasCustomWeights();
  const health = appState.dataHealth || { ok: true, totalSources: 0, okSources: 0, summaryLabel: '수집 정상' };

  // Register unified export context (weekly digest text + top 100 candidates CSV)
  const digestText = extras.newVideos7d == null ? null : buildWeeklySummaryText({
    dataEnd: appState.dataEnd,
    prevDate: diff.prevDate,
    latestDate: diff.latestDate,
    newEntrants: diff.newEntrants,
    risers: diff.risers,
    signalStats: extras.signalStats,
    newVideos7d: extras.newVideos7d,
    top5,
    health,
  });
  if (digestText == null) appState.weeklyDigestText = ''; // 예전 글이 남지 않게 — 복사할 때 새로 만듦
  setExportContext({
    digestText,
    csvLabel: '상위 후보 100팀 CSV 내려받기',
    csvFilename: `crate_digger_top100_${appState.dataEnd || 'export'}.csv`,
    csvHeaders: ['rank', 'team_key', 'display_name', 'genre', 'score', 'n_branch', 'venues', 'recent180', 'next_gig', 'first_seen', 'last_seen'],
    csvRows: candRows.slice(0, 100).map((r, i) => [
      i + 1,
      r.team_key,
      r.display_name || r.team_key,
      r.primary_genre || '',
      r.score ?? '',
      r.n_branch ?? 0,
      r.venues ?? 0,
      r.recent180 ?? 0,
      formatNextGigText(nextGigByTeam.get(r.team_key)),
      r.first_seen || '',
      r.last_seen || '',
    ]),
  });

  const periodLabel = alertsData?.snapshots?.before && alertsData?.as_of
    ? `${alertsData.snapshots.before} ~ ${alertsData.as_of}`
    : (diff.prevDate && diff.latestDate ? `${diff.prevDate} → ${diff.latestDate}` : `기준 ${asOf}`);

  const weeklyOneLineHtml = buildWeeklyOneLineHtml(alertsData, diff);
  const snapshotSublineHtml = buildSnapshotSublineHtml(diff, extras);
  const debutTotal = debutData?.total || 0;
  const debutMent = debutData?.mentioned?.length || 0;

  // 사람 검수 요약(지금 확인할 것 마지막 줄) — 파일이 없으면 줄이 빠짐
  const reviewRows = await loadReviewQueue();
  const reviewSummary = reviewRows.length ? {
    rows: reviewRows.length,
    teams: new Set(reviewRows.map(r => r.team_key)).size,
    byReason: Object.entries(reviewRows.reduce((m, r) => ({ ...m, [r.reason_label]: (m[r.reason_label] || 0) + 1 }), {})),
  } : null;
  // 이번 주 새로 발매한 상위 후보(지금 확인할 것) — 못 읽으면 그 줄만 빠짐
  const releaseSql = releaseWeekSql(asOf);
  const weekReleaseRows = releaseSql ? await runRawSql(releaseSql).then(res => res.rows).catch(() => []) : [];
  const releaseList = weekReleases(weekReleaseRows, candRankMap);
  // 곧 발표 달력 · 예측 명단 — 없으면 그 줄만 빠짐
  const [outcomeCalendar, predictionIndex, qualityCard, reviewInbox] = await Promise.all([
    fetchJson('data/outcome_calendar.json', true).catch(() => null),
    fetchJson('predictions/index.json', true).catch(() => null),
    fetchJson(SCORECARD_JSON, true).catch(() => null),   // 데이터 품질 '11-28 아침 대비' 한 줄 (이번 주 숫자 접힘 안)
    fetchJson('data/review_inbox.json', true).catch(() => null),   // 웹에서 올린 검수 결과 중 반영 대기 수 (0이면 줄 없음)
  ]);
  // '이번 주 볼 신인' 이유: 발굴과 같이 상위 100팀에서 드문 이유부터 (why_rank.js)
  // 홈에선 도시 표(660KB)를 따로 받지 않음 — 이미 받았을 때만 '지방 기반'
  const pickWhy = rankWhyLines(candRows.slice(0, 100).map(r => whyFacts(r, appState)), { asOf });
  // 저장한 조건마다 '새로 맞은 팀' — 홈 '내 목록 소식' 칸에 3줄만 채움 (진짜는 내 목록 › 저장한 필터)
  async function fillSavedSlots() {
    const host = root.querySelector('[data-mine-news="saved"]');
    if (!host) return;
    const list = listSavedFilters().slice(0, 3);
    const results = await Promise.all(list.map(it => querySavedNewMatches(it.spec, appState.dataEnd).catch(() => null)));
    if (!host.isConnected) return;
    list.forEach((it, i) => {
      const slot = host.querySelector(`[data-saved-slot="${CSS.escape(it.id)}"]`);
      if (slot) slot.textContent = savedSlotText(results[i]);
    });
  }

  function paint() {
    const watchKeys = new Set(getWatchlist().map(w => w.team_key));
    const subVenues = new Set(listVenueSubs());

    // 관심 팀·구독 공연장 무대 먼저 → 7일 안만 (공연 일정 '이번 주'와 같은 범위)
    const prioritizedUpcoming = upcomingCandEvents
      .map((ev, origIdx) => {
        const hasWatched = ev.candidateTeams.some(t => watchKeys.has(t.team_key))
          || ev.otherTeams.some(t => watchKeys.has(t.team_key));
        const isSubVenue = subVenues.has(String(ev.venue || '').trim());
        const priority = (hasWatched ? 2 : 0) + (isSubVenue ? 1 : 0);
        return { ev, origIdx, hasWatched, isSubVenue, priority };
      })
      .sort((a, b) => (b.priority > 0 ? 1 : 0) - (a.priority > 0 ? 1 : 0) || b.priority - a.priority || a.origIdx - b.origIdx);
    const weekUpcoming = upcomingWithinDays(prioritizedUpcoming, asOf);
    const weekTeamCount = new Set(weekUpcoming.flatMap(({ ev }) => ev.candidateTeams.map(t => t.team_key))).size;

    // '이번 주 숫자' — 예전 접힘('위 칸의 자세한 판')에서 브리핑 아래 한 줄로 옮김
    const numbersHtml = [weeklyOneLineHtml, snapshotSublineHtml].filter(Boolean).join('<span class="home-dot" aria-hidden="true">·</span>')
      + (customW ? ' <span class="briefing-tag">사용자 가중치</span>' : '');

    const chartsPreviewHtml = `
      <section class="home-charts-section" aria-label="차트 맛보기">
        <div class="home-charts-grid">
          <article class="block home-chart-card">
            <div class="block-head">
              <div>
                <h2>떠오르는 5</h2>
                <span class="block-meta">최근 30일 신호 증가 · 소형 무대 위주</span>
              </div>
            </div>
            ${renderRisingPreviewHtml(risingRows)}
            ${seeAllHtml('#/charts/rising', '떠오르는 차트에서 모두 보기')}
          </article>

          <article class="block home-chart-card">
            <div class="block-head">
              <div>
                <h2>갓 데뷔 5</h2>
                <span class="block-meta">${debutTotal > 0 ? `최근 12개월 첫 발매 ${fmtInt(debutTotal)}팀 · 언급 ${fmtInt(debutMent)}팀` : '최근 12개월 첫 발매 신인'}</span>
              </div>
            </div>
            ${renderDebutPreviewHtml(debutData)}
            ${seeAllHtml('#/charts/debut', '갓 데뷔 차트에서 모두 보기')}
          </article>
        </div>
      </section>
    `;

    // 수집 이상은 모든 화면 위 배너(app.js)와 '지금 확인할 것'에 이미 있어 홈 아래 띠는 두지 않는다 (2026-12-01 같은 안내 세 번)

    root.innerHTML = `
      <div class="home-page" id="homePageRoot">
        ${homeLayoutHtml({
          brief: briefHtml(briefItems({ alerts: alertsData, health: appState.dataHealth, review: reviewSummary, releases: releaseList,
            calendar: outcomeCalendar, predictions: predictionIndex, inbox: reviewInbox }),
          { asOf, updated: updatedLine(appState.meta), numbersHtml: `<span class="home-date-tag mono">${escapeHtml(periodLabel)}</span> ${numbersHtml}`, extraHtml: baselineLineHtml(qualityCard) }),
          picks: weeklyPicksHtml(pickWeeklyTeams(candRows, alertsData?.alerts || [], asOf), pickWhy),
          onboarding: renderOnboardingStripHtml(),
          charts: chartsPreviewHtml,
          upcoming: homeUpcomingHtml({ items: weekUpcoming, teamCount: weekTeamCount }),
          mineNews: mineNewsCardHtml({ alertsData, watchKeys, subVenues: [...subVenues], saved: listSavedFilters() }),
          footer: renderEvidenceFooterHtml({ extraNote: [tuningSummary?.fairShort, tuningSummary?.festShort].filter(Boolean).join(' · ') }),
        })}
      </div>
    `;

    wireAvatarFallbacks(root);
    wireSpotifyButtons(root);
    fillSavedSlots();
    root.querySelector('#homeMineNews')?.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-saved-apply]');
      if (!btn) return;
      const it = listSavedFilters().find(x => x.id === btn.dataset.savedApply);
      if (it) applySavedFilter(it);
    });
  }

  paint();

  // Live-update alerts summary, onboarding cards & priority upcoming gigs on watchlist / venue sub changes
  const onWatchChange = () => {
    const host = root.querySelector('#homePageRoot');
    if (!host || !host.isConnected) {
      window.removeEventListener('app:watchlist', onWatchChange);
      window.removeEventListener('app:venue-subs', onWatchChange);
      return;
    }
    paint();
  };
  window.addEventListener('app:watchlist', onWatchChange);
  window.addEventListener('app:venue-subs', onWatchChange);
}
