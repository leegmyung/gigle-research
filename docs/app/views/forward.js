/**
 * 검증 › 앞으로 검증(예측 명단) (#/verify/forward)
 * 매주 고정한 점수 상위 명단(docs/predictions/<날짜>.json)을 고정일 뒤 발표된 정답·큰 페스티벌 첫 출연과 맞춘 결과.
 * 데이터: docs/predictions/index.json (scripts/prediction_log.py 가 만든다). 고정 명단은 고치지 않는다.
 */
import { setExportContext } from '../state.js';
import { fetchJson } from '../db.js';
import { escapeHtml, fmtInt, renderActionBanner } from '../ui.js';
import { easyText } from '../easy_terms.js';

function hitCell(t) {
  if (!t) return '—';
  return `<strong>${fmtInt(t.hits.length)}</strong> <span class="small muted">(무작위 ${Number(t.expected || 0).toFixed(1)})</span>`;
}

function summaryTableHtml(lists) {
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>고정일</th>
            <th class="num">지난 날</th>
            <th class="num">정답 상위 50</th>
            <th class="num">정답 상위 100</th>
            <th class="num">페스티벌 첫 출연 상위 100</th>
            <th class="num">후보 전체 새 정답</th>
          </tr>
        </thead>
        <tbody>
          ${lists.map(l => `
            <tr>
              <td class="nowrap">${escapeHtml(l.date)}</td>
              <td class="num">${fmtInt(l.days)}일</td>
              <td class="num">${hitCell(l.answers?.['50'])}</td>
              <td class="num">${hitCell(l.answers?.['100'])}</td>
              <td class="num">${hitCell(l.festival_first?.['100'])}</td>
              <td class="num">${fmtInt(l.answers?.['100']?.pool_hits || 0)}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>
  `;
}

function listTableHtml(list) {
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th class="num">순위</th>
            <th>팀</th>
            <th class="num">점수</th>
            <th>이유</th>
            <th>고정 뒤 적중</th>
          </tr>
        </thead>
        <tbody>
          ${list.top.map(t => `
            <tr>
              <td class="num">${fmtInt(t.rank)}</td>
              <td><a href="#/team/${encodeURIComponent(t.team_key)}">${escapeHtml(t.name)}</a></td>
              <td class="num">${Number(t.score).toFixed(2)}</td>
              <td class="small muted">${escapeHtml(easyText(t.reason))}</td>
              <td class="small">${t.hit ? `<strong>${escapeHtml(t.hit)}</strong>` : '<span class="muted">아직</span>'}</td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>
  `;
}

export async function renderForwardView(root) {
  setExportContext({ csvLabel: '', csvFilename: '', csvHeaders: [], csvRows: [] });
  const idx = await fetchJson('predictions/index.json', true);
  const lists = Array.isArray(idx?.lists) ? idx.lists : [];
  const latest = lists[0];

  const bannerHtml = renderActionBanner({
    title: '앞으로 검증 (예측 명단)',
    lead: latest
      ? `매주 월요일 점수 상위 100팀을 고정해 둬요. 지금 명단 <strong>${fmtInt(lists.length)}개</strong>, 가장 최근 명단은 고정한 지 <strong>${fmtInt(latest.days)}일</strong> 지났어요.`
      : '아직 고정한 명단이 없어요.',
    todo: '고정한 뒤에 새로 발표된 정답과 큰 페스티벌(펜타포트·GMF·뷰민라) 본무대 첫 출연만 적중으로 세어요. 정답은 1년에 몇 번 몰려서 나오므로 6~12개월은 지나야 판단할 수 있어요.',
    buttonsHtml: '<a class="btn btn-sm" href="#/verify/backtest">과거 기준 검증 →</a>',
  });

  if (!latest) {
    root.innerHTML = `${bannerHtml}<div class="notice">docs/predictions/index.json 이 없어요 (scripts/prediction_log.py --freeze 로 만들어요).</div>`;
    return;
  }

  root.innerHTML = `
    ${bannerHtml}
    <section class="block">
      <div class="block-head">
        <div>
          <h2>1. 고정일 이후 적중</h2>
          <span class="block-meta">괄호는 같은 후보 전체에서 아무렇게나 골랐을 때 기대되는 적중 수 · 채점 ${escapeHtml(idx.scored_at || '-')}</span>
        </div>
      </div>
      ${summaryTableHtml(lists)}
    </section>
    <section class="block">
      <div class="block-head">
        <div>
          <h2>2. ${escapeHtml(latest.date)} 명단 (상위 ${fmtInt(latest.top.length)})</h2>
          <span class="block-meta">후보 ${fmtInt(latest.pool_size)}팀 · 데이터 기준일 ${escapeHtml(latest.data_end || '-')} · 점수 판 ${escapeHtml(latest.score_version || '-')} · 커밋 ${escapeHtml(latest.commit || '-')}</span>
        </div>
      </div>
      ${listTableHtml(latest)}
    </section>
  `;
}
