/**
 * 주간 품질 점수판 표 (2026-11-29) — docs/data/quality_scorecard.json(scripts/quality_scorecard.py)을
 * 검증 › 데이터 품질 화면의 표 한 장으로 그린다. 기준: docs/metadata_quality.md, 정렬: docs/layout_rules.md
 * (숫자 칸·머리글 오른쪽 정렬, 변동 ▲▼ 은 숫자 뒤가 아니라 아래 줄). 순수 함수 — tests/js/quality_scorecard.test.mjs.
 */
import { escapeHtml } from './ui.js';

export const SCORECARD_JSON = 'data/quality_scorecard.json';
const ALL = { id: 'all', label: '전체' };

function num(v) {
  return String(Math.round(Number(v) * 10) / 10);
}

/** 변동 글자와 말풍선 — 지난 기록이 없으면 빈 값 */
function deltaParts(v, better) {
  if (v.delta === undefined || v.delta === null) return { text: '', tip: '' };
  if (v.delta === 0) return { text: '→', tip: `지난 기록 ${num(v.prev)}% 와 같음` };
  const up = v.delta > 0;
  const good = better === 'low' ? !up : up;
  return { text: `${up ? '▲' : '▼'}${num(Math.abs(v.delta))}`, tip: `지난 기록 ${num(v.prev)}% → ${num(v.pct)}% (${good ? '좋아짐' : '나빠짐'})` };
}

/**
 * 표 한 칸 — 위: 값(%), 아래 줄: 변동 · 분자/분모 · 설명
 * @param {{pct:?number,n:number,d:number,sub?:string,prev?:number,delta?:number}|undefined} v
 * @param {'high'|'low'} better 높을수록 좋은 값인지
 * @returns {string}
 */
export function scorecardCellHtml(v, better) {
  if (!v) return '<td class="num muted">—</td>';
  const sub = v.sub ? escapeHtml(v.sub) : '';
  if (v.pct === null || v.pct === undefined) {
    return `<td class="num muted">—${sub ? `<div class="small muted">${sub}</div>` : ''}</td>`;
  }
  const d = deltaParts(v, better);
  const under = [d.text, `${v.n}/${v.d}`, sub].filter(Boolean).join(' · ');
  return `<td class="num"${d.tip ? ` title="${escapeHtml(d.tip)}"` : ''}>${num(v.pct)}%<div class="small muted">${under}</div></td>`;
}

/**
 * 홈 '이번 주 숫자' 접힘 안 한 줄 — 데이터 품질의 고정 시점(예: 11-28 아침) 대비 요약. 요약이 없으면 ''
 * @param {object|null} card docs/data/quality_scorecard.json
 * @returns {string}
 */
export function baselineLineHtml(card) {
  const text = card?.baseline?.text;
  if (!text) return '';
  return `<p class="home-sub-line small muted" id="homeQualityLine">데이터 품질 — ${escapeHtml(text)} <a href="#/verify/quality">자세히</a></p>`;
}

/**
 * 점수판 블록(표 한 장) — 파일이 없거나 줄이 없으면 ''
 * @param {object|null} card docs/data/quality_scorecard.json
 * @returns {string}
 */
export function scorecardBlockHtml(card) {
  const rows = Array.isArray(card?.rows) ? card.rows : [];
  if (!rows.length) return '';
  const cols = [...(card.scopes || []), ALL];
  const groups = (card.groups || []).filter(g => rows.some(r => r.group === g.id));
  const head = cols.map(c => `<th class="num nowrap">${escapeHtml(c.label)}${c.teams ? `<div class="small muted">${escapeHtml(String(c.teams))}팀</div>` : ''}</th>`).join('');
  const body = groups.map((g) => {
    const lines = rows.filter(r => r.group === g.id).map(r => `
      <tr>
        <td class="col-name">${escapeHtml(r.label)}</td>
        ${cols.map(c => scorecardCellHtml(r.values?.[c.id], r.better)).join('')}
      </tr>`).join('');
    return `
      <tr class="qs-group"><th colspan="${cols.length + 1}" scope="colgroup">${escapeHtml(g.label)}${g.note ? ` <span class="small muted">${escapeHtml(g.note)}</span>` : ''}</th></tr>${lines}`;
  }).join('');
  const meta = [card.week, card.prev_week ? `지난 기록 ${card.prev_week}` : '첫 기록(비교 없음)', card.as_of ? `기준일 ${card.as_of}` : '']
    .filter(Boolean).map(escapeHtml).join(' · ');
  return `
    <section class="block" id="qualScorecard">
      <div class="block-head">
        <h2>메타데이터 품질 점수판</h2>
        <span class="block-meta">${meta}</span>
      </div>
      <p class="small muted">팀 정보가 얼마나 채워졌고 · 출처끼리 맞고 · 최근에 확인됐고 · 실제로 맞는지 주마다 봅니다. 칸 아래 줄 = 지난 기록과의 차이(▲▼) · 분자/분모. 정확도는 <a href="#/review">검수 화면의 표본 묶음</a>을 확인하면 채워져요.</p>
      ${card.baseline?.text ? `<p class="qs-baseline"><strong>${escapeHtml(card.baseline.text)}</strong></p>` : ''}
      <div class="table-wrap">
        <table class="data-table qs-table">
          <thead><tr><th class="col-name">항목</th>${head}</tr></thead>
          <tbody>${body}</tbody>
        </table>
      </div>
      <p class="small muted place-evidence">근거: scripts/quality_scorecard.py · 기준 문서 docs/metadata_quality.md · 주별 기록 docs/quality_scorecard.md</p>
    </section>`;
}
