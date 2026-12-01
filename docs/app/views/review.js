/**
 * 사람 검수 #/review[?team=키] (2026-11-29) — 상위 300 후보·정답 팀 중 사람이 봐야 할 것(scripts/review_queue.py)을
 * 이유별로 보여 주고, 줄마다 '맞음/틀림/모름 + 메모'를 브라우저에 저장, '검수 결과 올리기'(미리 채운 GitHub 이슈 — review_upload.js)로 넘긴다.
 * CSV 내려받기·결과 복사는 예비로 남긴다. 배운 규칙이 푼 점검용 줄(auto_rule)은 이유를 함께 보여 준다.
 */
import { appState } from '../state.js';
import { escapeHtml, fmtInt, SOURCE_LABELS } from '../ui.js';
import { easyEventText, easyText, easyWebNote } from '../easy_terms.js';
import {
  freshVerdicts, groupByReason, linksHtml, machineBadgeHtml, webCheckHtml, visibleGroupRows, loadReviewQueue, loadReviewSample, loadReviewToday, readVerdicts, saveVerdict, todayEta, todayRowHtml,
  subjectHref, verdictControlsHtml, verdictEntries, verdictHelp, verdictKey, verdictsCsv, withSampleRows,
} from '../review_data.js';
import { PRIVACY_NOTE, clearUploaded, markUploaded, pendingEntries, planUploads, readUploaded, verdictSig } from '../review_upload.js';

const ui = { reason: '', todoOnly: false, expanded: new Set(), plan: null };   // plan = 나눠 올리는 중인 이슈 묶음 {items, next}

function toast(msg) {
  window.dispatchEvent(new CustomEvent('app:toast', { detail: msg }));
}

function rowHtml(r, v, uploaded = {}) {
  const sub = [r.rank ? `후보 ${fmtInt(Number(r.rank))}위` : '', r.is_outcome === '1' ? '수상·선정 팀' : ''].filter(Boolean).join(' · ');
  const k = verdictKey(r);
  const tip = [easyWebNote(r.detail), r.summary, verdictHelp(r.reason)].filter(Boolean).join('\n');
  const up = v?.verdict || v?.memo ? uploaded[k] === verdictSig(v) : false;
  return `
    <tr data-rv-row="${escapeHtml(k)}" class="${v?.verdict ? 'is-done' : ''}">
      <td class="col-name" data-label="팀"><a href="${subjectHref(r)}"><strong>${escapeHtml(r.display_name || r.team_key)}</strong></a>${sub ? `<div class="small muted">${escapeHtml(sub)}</div>` : ''}</td>
      <td class="rv-detail" data-label="확인할 것" title="${escapeHtml(tip)}"><span class="why-clamp">${escapeHtml(easyWebNote(easyEventText(r.detail, SOURCE_LABELS)))}</span>${r.summary ? `<div class="small muted rv-summary">${escapeHtml(r.summary)}</div>` : ''}${machineBadgeHtml(r)}${webCheckHtml(r)}${r.auto_rule ? `<div class="small rv-auto">${escapeHtml(r.auto_rule)}</div>` : ''}</td>
      <td class="rv-links" data-label="근거">${linksHtml(r)}</td>
      <td class="rv-act" data-label="검수">
        ${verdictControlsHtml(r, v)}${up ? '<span class="rv-up-tag" title="검수 결과 이슈로 올렸어요">올림</span>' : ''}
      </td>
    </tr>`;
}

/** 맨 위 '오늘 먼저 볼 N개' — 영향 큰 순, 근거가 펼쳐진 줄 (scripts/review_assist.py pick_today) */
function todayHtml(today, verdicts, todoOnly) {
  if (!today.length) return '';
  const eta = todayEta(today, verdicts);
  const rows = today.filter(r => !todoOnly || !verdicts[verdictKey(r)]?.verdict);
  return `
    <section class="block rv-group rv-today" id="rvToday">
      <div class="block-head"><h2>오늘 먼저 볼 ${fmtInt(eta.total)}개</h2><span class="block-meta">${escapeHtml(eta.text)} · ${fmtInt(eta.done)} / ${fmtInt(eta.total)} 확인</span></div>
      <p class="small muted">영향이 큰 순서예요 — 상위 50 팀의 문제 → 수상·선정 팀 → 표본 검사(항목마다 1개). 근거 링크를 열어 보고 맞음/틀림/모름만 누르면 돼요. 줄마다 '맞음'이 무슨 뜻인지 적어 두었어요.</p>
      ${rows.length ? `<div class="table-wrap"><table class="data-table stack-table rv-table">
        <thead><tr><th class="num col-fit">순서</th><th class="col-name">팀</th><th>확인할 것</th><th>근거</th><th>검수</th></tr></thead>
        <tbody>${rows.map(r => todayRowHtml(r, verdicts[verdictKey(r)])).join('')}</tbody></table></div>`
        : '<p class="small muted">남은 것이 없어요.</p>'}
    </section>`;
}

/** @param {HTMLElement} root */
export async function renderReviewView(root) {
  // 검수 목록(의심스러운 것) + 이달 표본 검사(무작위 — 정확도 재기, scripts/quality_sample.py)
  const [queue, sample, today] = await Promise.all([loadReviewQueue(), loadReviewSample(), loadReviewToday()]);
  const all = withSampleRows(queue, sample);
  // 핵심 값이 바뀐 줄의 옛 판정은 빼고 본다(다시 확인) — review_data.js freshVerdicts
  const fresh = () => freshVerdicts([...all, ...today], readVerdicts());
  const findRow = key => all.find(r => verdictKey(r) === key) || today.find(r => verdictKey(r) === key);
  const team = appState.reviewTeam || '';
  let verdicts = fresh();
  // 화면 하나짜리 상자에 그리고 듣기도 여기에 단다(공용 viewRoot 에 달면 다른 화면으로 새어 나감)
  root.innerHTML = '<div class="rv-page"></div>';
  const page = root.firstElementChild;

  const uploadLabel = () => {
    if (ui.plan && ui.plan.next < ui.plan.items.length) return `검수 결과 올리기 ${ui.plan.next + 1}/${ui.plan.items.length}`;
    const n = pendingEntries(verdictEntries(all, verdicts), readUploaded()).length;
    return n ? `검수 결과 올리기 (${fmtInt(n)}줄)` : '검수 결과 올리기';
  };

  const paint = () => {
    const uploaded = readUploaded();
    const scoped = team ? all.filter(r => r.team_key === team) : all;
    const groups = groupByReason(scoped);
    const done = scoped.filter(r => verdicts[verdictKey(r)]?.verdict).length;
    const shownGroups = groups.filter(g => !ui.reason || g.reason === ui.reason);
    const chips = [`<button type="button" class="alerts-chip${ui.reason ? '' : ' is-active'}" data-rv-reason="" aria-pressed="${!ui.reason}">전체 <span class="alerts-chip-n">${fmtInt(scoped.length)}</span></button>`,
      ...groups.map(g => `<button type="button" class="alerts-chip${ui.reason === g.reason ? ' is-active' : ''}" data-rv-reason="${escapeHtml(g.reason)}" aria-pressed="${ui.reason === g.reason}">${escapeHtml(easyText(g.label))} <span class="alerts-chip-n">${fmtInt(g.rows.length)}</span></button>`)].join('');
    const body = shownGroups.map((g) => {
      const rows = g.rows.filter(r => !ui.todoOnly || !verdicts[verdictKey(r)]?.verdict);
      // 묶음마다 10줄만 먼저(이유 칩·팀을 골랐거나 '더 보기'를 누르면 전부) — 한 화면에 340줄·1,500단추가 한꺼번에 뜨지 않게
      const { shown, hidden } = visibleGroupRows(rows, { expanded: Boolean(ui.reason || team) || ui.expanded.has(g.reason) });
      return `
        <section class="block rv-group">
          <div class="block-head"><h2>${escapeHtml(easyText(g.label))}</h2><span class="block-meta">${fmtInt(g.rows.length)}건 · 우선순위 ${g.priority}</span></div>
          ${rows.length ? `<div class="table-wrap"><table class="data-table stack-table rv-table">
            <thead><tr><th class="col-name">팀</th><th>확인할 것</th><th>근거</th><th>검수</th></tr></thead>
            <tbody>${shown.map(r => rowHtml(r, verdicts[verdictKey(r)], uploaded)).join('')}</tbody></table></div>
            ${hidden > 0 ? `<div class="more-row"><span>${fmtInt(shown.length)} / ${fmtInt(rows.length)}건</span><button type="button" class="btn btn-sm" data-rv-more="${escapeHtml(g.reason)}">${fmtInt(hidden)}건 더 보기</button></div>` : ''}`
            : '<p class="small muted">남은 것이 없어요.</p>'}
        </section>`;
    }).join('');
    page.innerHTML = `
      <div class="discover-head">
        <h1 class="discover-title">사람 검수</h1>
        <p class="small muted">상위 300 후보·수상·선정 팀 중 자동으로 판단하기 어려운 것 — 맞음/틀림/모름과 메모를 남기면 이 브라우저에 저장되고, '검수 결과 올리기'를 누르면 GitHub 이슈 화면이 열려요 — '이슈 만들기'만 누르면 끝이에요. '표본 · …' 묶음은 매달 무작위로 뽑은 30개씩 — 값이 실제로 맞는지 재는 용도예요.</p>
      </div>
      <div class="rv-toolbar">
        <span class="rv-progress"><strong>${fmtInt(done)}</strong> / ${fmtInt(scoped.length)}건 검수${team ? ` · 팀 <strong>${escapeHtml(scoped[0]?.display_name || team)}</strong> 만 <a href="#/review">모두 보기</a>` : ''}</span>
        <label class="cf-crit-check"><input type="checkbox" id="rvTodo"${ui.todoOnly ? ' checked' : ''}><span>남은 것만</span></label>
        <span class="rv-export">
          <button type="button" class="btn btn-sm btn-primary" id="rvUpload">${escapeHtml(uploadLabel())}</button>
          <button type="button" class="btn btn-sm" id="rvCopy">결과 복사</button>
          <button type="button" class="btn btn-sm" id="rvCsv">CSV 내려받기</button>
        </span>
      </div>
      <p class="small muted rv-upload-note">${escapeHtml(PRIVACY_NOTE)}${Object.keys(uploaded).length ? ` · 올린 줄 ${fmtInt(Object.keys(uploaded).length)}개 <button type="button" class="btn btn-sm" id="rvUpClear">올림 표시 지우기</button>` : ''}</p>
      <div class="alerts-type-chips rv-chips" role="group" aria-label="이유">${chips}</div>
      ${!team && !ui.reason ? todayHtml(today, verdicts, ui.todoOnly) : ''}
      ${all.length ? body : '<section class="block"><p class="muted">검수 목록(review_queue.csv)이 아직 없어요 — scripts/review_queue.py 를 돌리면 생겨요.</p></section>'}
      <p class="small muted place-evidence">근거: 검수 목록 = scripts/review_queue.py (기성 의심 · 동명 위험 · 중복 의심 · 연결 애매 · 신인 미확인 · 표시 이름 이상 · 장르 추정·빈칸) · 표본 = scripts/quality_sample.py (달마다 항목별 30개, 고정 씨앗) · 결과는 이 브라우저에만 저장돼요</p>`;
  };

  /** 다음 이슈 하나를 새 탭으로 연다 — 브라우저가 한 번 누름에 탭 하나만 열어 주므로 나눈 이슈는 단추를 다시 눌러 차례로 */
  const uploadNext = () => {
    if (!ui.plan || ui.plan.next >= ui.plan.items.length) {
      const pending = pendingEntries(verdictEntries(all, verdicts), readUploaded());
      ui.plan = pending.length ? { items: planUploads(pending, { day: appState.dataEnd || new Date().toISOString().slice(0, 10) }), next: 0 } : null;
    }
    if (!ui.plan) { toast('새로 올릴 검수 결과가 없어요'); return; }
    const item = ui.plan.items[ui.plan.next];
    window.open(item.url, '_blank', 'noopener');
    markUploaded(item.keys);
    ui.plan.next += 1;
    const left = ui.plan.items.length - ui.plan.next;
    toast(left > 0 ? `${ui.plan.next}/${ui.plan.items.length} 이슈 화면을 열었어요 — '이슈 만들기'를 누르고, 단추를 한 번 더 눌러 다음 묶음(${left}개 남음)`
      : `이슈 화면을 열었어요 — '이슈 만들기'만 누르면 끝이에요 (${fmtInt(item.keys.length)}줄)`);
    paint();
  };

  paint();

  page.addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.rvMore) {
      ui.expanded.add(b.dataset.rvMore);
      paint();
      return;
    }
    if (b.dataset.rvReason !== undefined) {
      ui.reason = b.dataset.rvReason;
      paint();
      return;
    }
    if (b.id === 'rvUpload') {
      uploadNext();
      return;
    }
    if (b.id === 'rvUpClear') {
      clearUploaded();
      ui.plan = null;
      toast('올림 표시를 지웠어요 — 다음에 모두 다시 올라가요');
      paint();
      return;
    }
    if (b.dataset.rvVerdict) {
      const row = findRow(b.dataset.rvKey);
      if (!row) return;
      const cur = verdicts[b.dataset.rvKey] || {};
      const next = cur.verdict === b.dataset.rvVerdict ? '' : b.dataset.rvVerdict;   // 다시 누르면 지움
      saveVerdict(row, { verdict: next, memo: cur.memo || '' });
      verdicts = fresh();
      ui.plan = null;                                     // 판정이 바뀌면 나눠 올릴 묶음을 다시 짠다
      paint();
      return;
    }
    if (b.id === 'rvCsv' || b.id === 'rvCopy') {
      const csv = verdictsCsv(all, verdicts);
      const n = csv.trim().split('\n').length - 1;
      if (!n) { toast('아직 검수한 줄이 없어요'); return; }
      if (b.id === 'rvCsv') {
        const url = URL.createObjectURL(new Blob([`﻿${csv}`], { type: 'text/csv;charset=utf-8' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = `review_results_${appState.dataEnd || 'today'}.csv`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        toast(`검수 결과 ${n}줄을 내려받았어요`);
      } else {
        navigator.clipboard?.writeText(csv).then(() => toast(`검수 결과 ${n}줄을 복사했어요 — 대화창에 붙여 넣으세요`),
          () => toast('복사하지 못했어요 — CSV 내려받기를 써 주세요'));
      }
    }
  });
  page.addEventListener('change', (e) => {
    if (e.target.id === 'rvTodo') {
      ui.todoOnly = e.target.checked;
      paint();
      return;
    }
    const k = e.target.dataset?.rvMemo;
    if (!k) return;
    const row = findRow(k);
    if (!row) return;
    const cur = verdicts[k] || {};
    saveVerdict(row, { verdict: cur.verdict || '', memo: e.target.value });
    verdicts = fresh();
    ui.plan = null;
    const up = page.querySelector('#rvUpload');          // 다시 그리지 않음(옆 단추를 누르던 중일 수 있음) — 올릴 줄 수만 고침
    if (up) up.textContent = uploadLabel();
    toast('메모를 저장했어요');
  });
}
