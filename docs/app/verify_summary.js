/**
 * 검증 첫 화면 '이 점수, 믿을 만한가' 한 장 요약 + 질문형 탭 묶음 (2026-11-29).
 * 처음 보는 사람이 1분 안에: 기대 성능 범위 · 두 검증 지표 · 무작위 대비 몇 배 · 한계 3줄 · 앞으로 검증 진행.
 * 자료: docs/data/score_leak_audit.json(지금 판·같은 기준 판) · docs/data/festival_validation.json(수상·선정 판·페스티벌 판)
 *       · docs/predictions/index.json(예측 명단). 기대 성능 0.80~0.85 는 docs/validation_expand_2026-11-29.md 의 결론(자료 파일 없음).
 * 그리는 곳: docs/app/views/verify.js · 시험: tests/js/verify_summary.test.mjs. 검증 화면이라 '정답' 용어를 쓴다.
 */
import { escapeHtml, fmtInt } from './ui.js';

const DOC_BASE = 'https://github.com/leegmyung/gigle-research/blob/main/docs';
const EXPECTED_RANGE = '0.80~0.85';
const TOP_N = 50;

/** 탭 묶음 — 탭 id·주소는 그대로, 위에 질문만 붙인다 */
export const VERIFY_GROUPS = Object.freeze([
  { id: 'score', label: '점수가 맞나', ids: ['backtest', 'signals', 'evidence'] },
  { id: 'data', label: '데이터가 깨끗한가', ids: ['quality', 'grades', 'sql'] },
  { id: 'source', label: '출처별 성적', ids: ['scorecard'] },
  { id: 'forward', label: '앞으로 맞는지', ids: ['forward'] },
]);

/** @param {{id:string}[]} pages @returns {{id:string,label:string,pages:object[]}[]} (어느 묶음에도 없는 탭은 맨 앞 묶음 끝에) */
export function groupedPages(pages) {
  const list = Array.isArray(pages) ? pages : [];
  const known = new Set(VERIFY_GROUPS.flatMap(g => g.ids));
  const groups = VERIFY_GROUPS.map(g => ({ id: g.id, label: g.label, pages: g.ids.map(id => list.find(p => p.id === id)).filter(Boolean) }));
  const rest = list.filter(p => !known.has(p.id));
  if (rest.length) groups[0].pages.push(...rest);
  return groups.filter(g => g.pages.length);
}

const num = v => (typeof v === 'number' && Number.isFinite(v) ? v : null);
const fix3 = v => (num(v) === null ? '—' : v.toFixed(3));

function latestForward(predictions) {
  const lists = Array.isArray(predictions?.lists) ? predictions.lists : [];
  if (!lists.length) return { days: null, hits: null, k: null };
  const latest = lists.reduce((a, b) => (String(b.date) > String(a.date) ? b : a));
  const widest = Object.values(latest.answers || {}).reduce((a, b) => (Number(b.k) > Number(a?.k || 0) ? b : a), null);
  return { days: Number(latest.days) || 0, hits: Array.isArray(widest?.hits) ? widest.hits.length : 0, k: widest?.k || null };
}

/**
 * @param {{audit?: object|null, festival?: object|null, predictions?: object|null}} d
 */
export function verifySummary({ audit = null, festival = null, predictions = null } = {}) {
  const base = audit?.base || {};
  const fair = audit?.D_untargeted_debut || {};
  const cutoffs = Object.keys(base.auc_v2_by_cutoff || {}).length;
  const rows = num(base.rows);
  const hits = num(base.hits);
  const top50 = num(base.hits50_v2);
  const expectedRaw = cutoffs && rows && hits !== null ? (TOP_N * cutoffs * hits) / rows : null;
  const fwd = latestForward(predictions);
  const baseAuc = num(base.auc_v2);
  const fairAuc = num(fair.auc_v2);
  const limits = [
    '점수 가중치를 고를 때 안 본 기준일(2021~2022)에서는 0.80 안팎 — 본 기준일의 0.87은 낙관적인 값이에요.',
    fairAuc !== null && baseAuc !== null
      ? `모든 팀을 같은 기준으로 신인 판정하면 ${fairAuc.toFixed(3)} — 지금 판(${baseAuc.toFixed(3)})보다 약 ${(baseAuc - fairAuc).toFixed(2)} 낮아요.`
      : '모든 팀을 같은 기준으로 신인 판정하면 지금 판보다 약간 낮아요.',
    `정답(수상·선정)은 수가 적고 1년에 몇 번 몰려 나와${hits !== null ? `(기준일 합 ${fmtInt(hits)}팀)` : ''} 숫자가 흔들려요 — 앞으로 검증이 6~12개월 쌓여야 확실해져요.`,
  ];
  return {
    expected: EXPECTED_RANGE,
    awards: fix3(festival?.awards?.auc_v2),
    festival: fix3(festival?.festival?.auc_v2),
    top50Hits: top50,
    randomExpected: expectedRaw === null ? null : expectedRaw.toFixed(1),
    timesRandom: expectedRaw && top50 !== null ? Math.round(top50 / expectedRaw) : null,
    cutoffs: cutoffs || null,
    forwardDays: fwd.days,
    forwardHits: fwd.hits,
    forwardK: fwd.k,
    limits,
  };
}

function kpi(label, value, sub) {
  return `<div class="vs-kpi"><span class="vs-kpi-lbl">${escapeHtml(label)}</span><strong class="vs-kpi-val mono">${escapeHtml(value)}</strong><span class="vs-kpi-sub">${escapeHtml(sub)}</span></div>`;
}

/** 한 장 요약 상자 */
export function verifySummaryHtml(s) {
  const times = s.timesRandom === null ? '—' : `약 ${s.timesRandom}배`;
  const timesSub = s.timesRandom === null ? '자료 없음'
    : `상위 ${TOP_N}에 정답 ${fmtInt(s.top50Hits)}팀 (무작위 기대 ${s.randomExpected}팀, 기준일 ${s.cutoffs}개 합)`;
  const fwd = s.forwardDays === null ? '—' : `고정 ${s.forwardDays}일째`;
  const fwdSub = s.forwardDays === null ? '예측 명단 없음' : `적중 ${fmtInt(s.forwardHits)}${s.forwardK ? ` (상위 ${s.forwardK} 중)` : ''} · 6~12개월 지나야 판단`;
  return `
    <section class="block verify-summary" aria-labelledby="vsTitle">
      <div class="block-head">
        <h2 id="vsTitle">이 점수, 믿을 만한가</h2>
        <span class="block-meta">AUC = 정답 팀을 아닌 팀보다 위에 놓을 확률 (0.5 = 찍기, 1 = 완벽)</span>
      </div>
      <p class="vs-lead">무작위보다 확실히 낫고, 앞으로 기대할 실제 성능은 <strong>${escapeHtml(s.expected)}</strong>로 읽는 게 안전해요.</p>
      <div class="vs-kpis">
        ${kpi('기대 성능 (AUC)', s.expected, '처음 보는 시점까지 넣은 보수적 범위')}
        ${kpi('두 검증 지표', `${s.awards} · ${s.festival}`, '수상·선정 판 · 페스티벌 판 (자료 파일 기준)')}
        ${kpi('무작위 대비', times, timesSub)}
        ${kpi('앞으로 검증', fwd, fwdSub)}
      </div>
      <h3 class="vs-limits-title">한계</h3>
      <ul class="vs-limits">${s.limits.map(l => `<li class="vs-limit">${escapeHtml(l)}</li>`).join('')}</ul>
      <p class="small muted vs-links">더 보기:
        <a href="${DOC_BASE}/INDEX.md#%EA%B2%80%EC%A6%9D-%EC%A0%90%EC%88%98--%EB%B0%B1%ED%85%8C%EC%8A%A4%ED%8A%B8--%ED%8E%B8%ED%96%A5--%EC%98%A4%EB%A5%98-%EB%B6%84%EC%84%9D" target="_blank" rel="noopener noreferrer">문서 색인 › 검증</a> ·
        <a href="${DOC_BASE}/INDEX.md#%EB%8D%B0%EC%9D%B4%ED%84%B0-%ED%92%88%EC%A7%88--%EC%8B%A0%EC%9B%90-%EA%B2%80%EC%88%98" target="_blank" rel="noopener noreferrer">문서 색인 › 데이터 품질</a> ·
        <a href="#/verify/forward">앞으로 검증(예측 명단)</a></p>
    </section>`;
}
