// 차트 #/charts 정리 (2026-11-29) — 종류 고르기 한 줄 · 차트마다 뜻 한 줄(해요체) · 팀 이름 = 링크 · 같은 뜻 = 같은 색 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chartDeltaHtml, chartHeadHtml, chartMeaning, chartRowHtml, renderChartTabsHtml, TAB_LABELS } from '../../docs/app/chart_parts.js';

test('차트마다 뜻 한 줄 — 해요체, 어려운 말(v2·가중치·정의) 없이, 고른 장르·도시가 들어감', () => {
  for (const k of Object.keys(TAB_LABELS)) {
    const line = chartMeaning(k, '부산');
    assert.match(line, /(요|예요)\.$/, k);
    assert.doesNotMatch(line, /v2|가중치|정의/, k);
  }
  assert.match(chartMeaning('genre', '록·밴드'), /대표 장르가 록·밴드인 팀/);
  assert.match(chartMeaning('city', '부산'), /부산인 팀/);
});

test('머리: 종류 탭과 장르·도시 칸이 한 줄(chart-kind-row) · 뜻 한 줄 + ⓘ · 강조색 상자 없음 · 같은 말 반복 없음', () => {
  const picker = '<label class="chart-picker">장르 <select data-chart-pick="genre"></select></label>';
  const html = renderChartTabsHtml('genre', '록·밴드', { pickerHtml: picker, discoverHref: '#/discover?genre=x' });
  const row = html.match(/<div class="chart-kind-row">([\s\S]*?)<\/div>/)[1];
  assert.match(row, /class="chart-tabs"/);
  assert.match(row, /data-chart-pick="genre"/, '장르 칸이 탭과 같은 줄');
  assert.match(html, /aria-current="page">장르별<\/a>/, "탭 이름에 '· 록·밴드'를 또 붙이지 않음(칸에 보임)");
  assert.match(html, /<p class="chart-def">(&#39;|')전체(&#39;|')와 같은 점수로/);
  assert.match(html, /cd-infotip|data-tip|infotip/i);
  assert.doesNotMatch(html, /이 차트의 정의/);
  assert.equal((html.match(/필터를 바꿀 수 없어요|필터 없음/g) || []).length, 0, "'바꿀 수 없다'는 말은 단추 하나로 충분");
  assert.match(html, /href="#\/discover\?genre=x"/);
});

test('팀 이름 = 팀 페이지 링크(발굴과 같은 row-team-link) · 줄에 사진·▶ 단추 없음 · 발굴 단계는 이름 아래', () => {
  const r = { team_key: 't1', display_name: '칩 포스트 갱', primary_genre: '록·밴드', score: 7.58 };
  const html = chartRowHtml(r, 0, { prevPos: 3, stage: 2, kind: 'all', why: '부산 기반 · 첫 발매 9개월' });
  assert.match(html, /<a class="row-team-link" href="#\/team\/t1">칩 포스트 갱<\/a>/);
  assert.doesNotMatch(html, /<img|class="avatar|data-play/);
  assert.match(html, /row-team-sub[^>]*>[\s\S]*stage[\s\S]*록·밴드/);
  assert.match(html, /<td class="chart-why col-clip" title="부산 기반 · 첫 발매 9개월">/);
  assert.match(html, /7\.58/);
});

test('지난주 대비 색: 발굴 순위 변동과 같음 — ▲·새로 is-up, ▼ is-down, 같음 is-flat', () => {
  assert.match(chartDeltaHtml(1, 3), /is-up[^>]*>▲2</);
  assert.match(chartDeltaHtml(5, 2), /is-down[^>]*>▼3</);
  assert.match(chartDeltaHtml(2, 2), /is-flat/);
  assert.match(chartDeltaHtml(2, undefined), /is-up[^>]*>새로</);
});

test('표 머리와 줄 칸 수가 같음 · 모든 줄이 같던 칸(신호 종류)·주목 이유와 겹치던 칸(공연장 2년)·따로 있던 단계 칸은 없음', () => {
  const ths = (chartHeadHtml().match(/<th/g) || []).length;
  const tds = (chartRowHtml({ team_key: 'x' }, 0, {}).match(/<td/g) || []).length;
  assert.equal(ths, tds);
  assert.doesNotMatch(chartHeadHtml(), /신호 종류|공연장\(2년\)|근거|>단계</);
  assert.match(chartHeadHtml(), /주목 이유/);
});
