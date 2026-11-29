// 발굴 왼쪽 필터 접기 (2026-11-29 2차) — 자주 쓰는 묶음(팀: 장르·지역 / 발굴 단계)만 펼치고
// 나머지(첫 발매·신호·변화·세부 기준)는 제목만. 고른 값이 있으면 펼친 채로, 제목 옆에 고른 개수 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { renderCandPanelHtml, panelGroupActiveCounts } from '../../docs/app/components/cand_filters.js';

function st(over = {}, cfgOver = {}) {
  return {
    cfg: { genre: '', branches: ['공연', '선정·지원', '발매', '큐레이션'], period_days: 0, newcomer_years: 3,
      exclude_famous: true, only_no_outcome: true, limit: 100, ...cfgOver },
    candPreset: '', candReleaseMonths: 0, candStage: '', candRegion: '', candMove: '', candQuery: '',
    candCity: '', candTier: '', candGenreInf: '', candView: '', validGenres: ['록·밴드'],
    ...over,
  };
}
const COUNTS = {
  total: 100, genres: new Map([['록·밴드', 66]]), releaseMonths: { 6: 5, 12: 13, 18: 20, 24: 30, 36: 40 },
  stages: { 0: 84, 1: 10, 2: 50, 3: 13, 4: 9 }, branches: { 공연: 90, '선정·지원': 13, 발매: 80, 큐레이션: 40 },
  moves: { new: 3, riser: 5, upcoming: 23 }, hasCityData: true, nonSeoul: 9, cities: new Map([['부산', 4]]),
  hasLadder: true, tiers: { S: 10, M: 40, L: 80 },
};
const groupTag = (html, key) => (html.match(new RegExp(`<details class="dp-group[^"]*" data-group="${key}"[^>]*>`)) || [''])[0];

test('기본: 팀·단계만 펼침, 첫 발매·신호·변화·세부 기준은 접힘', () => {
  const html = renderCandPanelHtml({ appState: st(), counts: COUNTS });
  for (const k of ['team', 'stage']) assert.match(groupTag(html, k), / open/, k);
  for (const k of ['release', 'signal', 'change', 'criteria']) {
    assert.ok(groupTag(html, k), `${k} 묶음 있음`);
    assert.doesNotMatch(groupTag(html, k), / open/, k);
  }
  assert.doesNotMatch(html, /dp-group-n/, '고른 값이 없으면 개수 꼬리표 없음');
});

test('고른 값이 있으면 접힌 묶음도 펼치고 제목 옆에 고른 개수', () => {
  const html = renderCandPanelHtml({ appState: st({ candTier: 'M', candMove: 'new' }, { branches: ['공연'] }), counts: COUNTS });
  assert.match(groupTag(html, 'signal'), / open/);
  assert.match(html, /data-group="signal"[^>]*><summary[^>]*>신호<span class="dp-group-n"[^>]*>2개 고름<\/span>/);
  assert.match(groupTag(html, 'change'), / open/);
  assert.doesNotMatch(groupTag(html, 'criteria'), / open/);
});

test('묶음별 고른 개수: 기본값과 다른 것만 센다', () => {
  assert.deepEqual(panelGroupActiveCounts(st()), { team: 0, stage: 0, release: 0, signal: 0, change: 0, criteria: 0 });
  const n = panelGroupActiveCounts(st({ candRegion: 'non_seoul', candCity: '부산', candReleaseMonths: 12 },
    { genre: '록·밴드', period_days: 30, exclude_famous: false, limit: 200 }));
  assert.equal(n.team, 3);
  assert.equal(n.release, 1);
  assert.equal(n.change, 1);
  assert.equal(n.criteria, 2);
});

test('사용자가 연 묶음은 다시 그려도 열린 채로 (openState)', () => {
  const html = renderCandPanelHtml({ appState: st(), counts: COUNTS, openState: { criteria: true, team: false } });
  assert.match(groupTag(html, 'criteria'), / open/);
  assert.doesNotMatch(groupTag(html, 'team'), / open/);
});

test("'추정 장르 팀도 포함'은 장르를 골랐을 때만 (꺼진 채 늘 보이던 칸 정리)", () => {
  assert.doesNotMatch(renderCandPanelHtml({ appState: st(), counts: COUNTS }), /candGenreInfChk/);
  assert.match(renderCandPanelHtml({ appState: st({}, { genre: '록·밴드' }), counts: COUNTS }), /id="candGenreInfChk" checked/);
});
