/**
 * 공연장 개요의 머리 숫자 칸 · 첫 출연 비율 블록 (2026-11-29 같은 숫자 정돈 — docs/ux_review_2026-11-29.md Ⓐ).
 * '첫 무대 신인 25% (361팀 중 92팀)'·'수상·선정 전에 선 팀 53팀'은 맨 위 질문 상자(insight_text.venueQuestions)가
 * 문장으로 답하므로 여기서는 되풀이하지 않는다. 그리는 곳: docs/app/views/venue.js · 시험: tests/js/venue_overview.test.mjs
 */
import { escapeHtml, fmtInt, fmtNum, infoTip, INFO_TIPS } from './ui.js';

const HIGH_SHARE = 40;
const MID_SHARE = 20;

/** 머리 숫자 칸 2개 — 최근 12개월 공연 · 발굴 주목도 (질문 상자에 없는 숫자만) */
export function headKpiHtml(profile, { asOf = '' } = {}) {
  const disc = profile?.discovery || null;
  const nights12 = disc?.nights_12m;
  const hasScore = disc && disc.score !== null && disc.score !== undefined;
  return `
        <div class="venue-kpi-strip">
          <div class="venue-kpi-card">
            <span class="venue-kpi-lbl">최근 12개월 공연${infoTip('최근 12개월 공연', INFO_TIPS.venue_nights_12m, { compact: true })}</span>
            <strong class="venue-kpi-val mono">${nights12 !== undefined && nights12 !== null ? `${fmtInt(nights12)}일` : '—'}</strong>
            <span class="venue-kpi-sub">같은 날 = 1일${asOf ? ` · 기준 ${escapeHtml(asOf)}` : ''}</span>
          </div>
          <div class="venue-kpi-card">
            <span class="venue-kpi-lbl">발굴 주목도${infoTip('발굴 주목도', INFO_TIPS.venue_discovery, { compact: true })}</span>
            <strong class="venue-kpi-val mono">${hasScore ? fmtNum(disc.score, 1) : '—'}</strong>
            <span class="venue-kpi-sub">${disc ? `0~100 · 최근 12개월 ${fmtInt(disc.nights_12m || 0)}일` : '최근 12개월 공연 없음'}</span>
          </div>
        </div>`;
}

function shareKind(pctNum) {
  if (pctNum >= HIGH_SHARE) {
    return { cls: 'is-high', label: '신인 첫 무대 비중 높음',
      desc: '데이터상 처음 포착된 무대가 이 공연장인 팀이 많습니다. 극초기 신인을 가장 먼저 만날 수 있는 등용문 성격의 무대입니다.' };
  }
  if (pctNum >= MID_SHARE) {
    return { cls: 'is-mid', label: '신인·기성 혼합 무대',
      desc: '처음 무대에 오르는 신인과 이미 다른 무대를 거친 팀이 고르게 섞여 출연하는 공연장입니다.' };
  }
  return { cls: 'is-low', label: '경험 팀 중심 무대',
    desc: '대부분 다른 공연장에서 활동한 뒤 오르는 무대입니다. 신인의 첫 데뷔보다는 다음 단계로 올라서는 구간에 가깝습니다.' };
}

/** 첫 출연 비율 블록 — 막대·성격 꼬리표·설명 (비율 숫자와 팀 수는 위 질문 상자에) */
export function firstTimerCardHtml(profile, noteText = '') {
  const teams1y = Number(profile?.teams_1y || 0);
  const share = profile?.first_timer_share_1y;
  const pctNum = share !== null && share !== undefined && Number.isFinite(Number(share))
    ? Math.max(0, Math.min(100, Number(share) * 100))
    : null;
  const has = pctNum !== null && teams1y > 0;
  const kind = has ? shareKind(pctNum)
    : { cls: 'is-neutral', label: '기록 없음', desc: '최근 1년 출연 팀이 없어 첫 출연 비율을 계산하지 않았습니다.' };
  return `
    <div class="venue-first-timer-wrap">
      <div class="venue-card-head">
        <h2>첫 출연 비율${infoTip('첫 출연 비율', INFO_TIPS.first_timer_share)}</h2>
        <span class="venue-stage-tag ${kind.cls}">${escapeHtml(kind.label)}</span>
      </div>
      ${has ? `
        <div class="venue-share-bar" role="img" aria-label="첫 출연 비율 ${pctNum.toFixed(0)}%" title="첫 출연 비율 ${pctNum.toFixed(0)}% — 숫자는 위 '신인을 일찍 세우는 곳인가?'에">
          <div class="venue-share-fill ${kind.cls}" style="width:${pctNum.toFixed(1)}%"></div>
        </div>` : ''}
      <p class="venue-share-desc">${escapeHtml(kind.desc)}</p>
      ${noteText ? `<p class="venue-card-note">${escapeHtml(noteText)}</p>` : ''}
    </div>
  `;
}
