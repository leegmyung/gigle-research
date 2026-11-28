// 사용 안내 #/help — 처음 쓰는 A&R 담당자가 5분 안에 읽는 길이 (2026-11-29 지금 화면에 맞게 다시 씀).
// 아침 10분 사용법 · 메뉴 · 자주 쓰는 흐름 · 꼬리표 뜻 · 단축키. 내용은 docs/app/help_content.js (시험 tests/js/help_content.test.mjs).
import { escapeHtml } from '../ui.js';
import { HELP_FLOWS, HELP_KEYS, HELP_MENUS, HELP_TAGS, MORNING_STEPS } from '../help_content.js';

const DOC_BASE = 'https://github.com/leegmyung/gigle-research/blob/main/docs';

export async function renderHelpView(root) {
  root.innerHTML = `
    <section class="help-view">
      <h1 class="view-title">사용 안내</h1>
      <p class="muted">Gigle Research는 국내 인디 신인을 일찍 찾는 앱이에요. 데이터는 매일 21시에 새로 들어와요.
        위쪽 검색창(<kbd>/</kbd>)으로 팀·공연장·도시·페스티벌을 바로 찾을 수 있어요.</p>

      <section class="block help-block help-morning" aria-labelledby="helpMorning">
        <h2 id="helpMorning">아침 10분 사용법</h2>
        <ol class="help-flows">
          ${MORNING_STEPS.map(s => `<li><h3><a href="${s.href}">${escapeHtml(s.label)}</a> <span class="small muted">${escapeHtml(s.minutes)}</span></h3><p>${escapeHtml(s.text)}</p></li>`).join('')}
        </ol>
      </section>

      <section class="block help-block" aria-labelledby="helpMenus">
        <h2 id="helpMenus">메뉴</h2>
        <dl class="help-menus">
          ${HELP_MENUS.map(m => `<dt><a href="${m.href}">${escapeHtml(m.label)}</a></dt><dd>${escapeHtml(m.text)}</dd>`).join('')}
        </dl>
      </section>

      <section class="block help-block" aria-labelledby="helpFlows">
        <h2 id="helpFlows">자주 쓰는 흐름</h2>
        <ol class="help-flows">
          ${HELP_FLOWS.map(f => `<li><h3>${escapeHtml(f.title)}</h3><p>${escapeHtml(f.text)}</p></li>`).join('')}
        </ol>
      </section>

      <section class="block help-block" aria-labelledby="helpTags">
        <h2 id="helpTags">꼬리표 뜻</h2>
        <dl class="help-tags">
          ${HELP_TAGS.map(([label, cls, desc]) => `<dt><span class="${cls}">${escapeHtml(label)}</span></dt><dd>${escapeHtml(desc)}</dd>`).join('')}
        </dl>
      </section>

      <section class="block help-block" aria-labelledby="helpKeys">
        <h2 id="helpKeys">단축키</h2>
        <table class="help-keys">
          <tbody>${HELP_KEYS.map(([k, d]) => `<tr><th scope="row"><kbd>${escapeHtml(k)}</kbd></th><td>${escapeHtml(d)}</td></tr>`).join('')}</tbody>
        </table>
      </section>

      <p class="muted small">더 자세히: <a href="${DOC_BASE}/glossary.md" target="_blank" rel="noopener noreferrer">용어 정리</a> ·
        <a href="${DOC_BASE}/methods.md" target="_blank" rel="noopener noreferrer">방법론</a> ·
        <a href="${DOC_BASE}/app_structure_v2.md" target="_blank" rel="noopener noreferrer">화면 구조</a></p>
    </section>`;
}
