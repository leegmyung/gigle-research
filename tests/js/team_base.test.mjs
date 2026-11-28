// 팀 활동 기반(team_base.js) — '지방 기반 팀' 표시·발굴 '지방 씬' 필터가 같은 판정을 쓴다 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { baseLabel, isLocalBase } from '../../docs/app/team_base.js';

test('지방 기반 = base local 만 (투어·근거 부족은 아님)', () => {
  assert.equal(isLocalBase({ home_city: '부산', base: 'local' }), true);
  assert.equal(isLocalBase({ home_city: '부산', base: 'mixed' }), false);   // 동점·여러 도시 (해외 팀 투어 모양)
  assert.equal(isLocalBase({ home_city: '부산', base: '', nights_2y: 1, base_known: true }), false);
  assert.equal(isLocalBase({ home_city: '서울', base: 'seoul' }), false);
  assert.equal(isLocalBase(null), false);
});

test('옛 team_cities.csv(base 칸 없음)는 예전 규칙(활동 도시 ≠ 서울)', () => {
  assert.equal(isLocalBase({ home_city: '대구' }), true);
  assert.equal(isLocalBase({ home_city: '서울' }), false);
  assert.equal(isLocalBase({ home_city: '' }), false);
});

test('짧은 표시 문구', () => {
  assert.equal(baseLabel({ home_city: '부산', base: 'local' }), '지방 기반 · 부산');
  assert.equal(baseLabel({ home_city: '서울', base: 'seoul' }), '서울 기반');
  assert.equal(baseLabel({ home_city: '대구', base: 'mixed', away_cities_2y: 3 }), '여러 도시 (4곳)');
  assert.equal(baseLabel({ home_city: '부산', base: '' }), '');
  assert.equal(baseLabel({ home_city: '부산', base: 'foreign' }), '해외 팀');
  assert.equal(isLocalBase({ home_city: '부산', base: 'foreign' }), false);
  assert.equal(baseLabel(null), '');
});

test('팀 머리 지역 칸: 지방 기반이면 꼬리표, 아니면 도시 이름만', async () => {
  const { renderTeamFactsHtml } = await import('../../docs/app/views/team_head.js');
  const base = { teamKey: 't', stageInfo: null, rc: null, hasCityData: true, firstRelease: '2025-01-01', genre: '' };
  assert.match(renderTeamFactsHtml({ ...base, homeCity: '부산', cityInfo: { home_city: '부산', base: 'local' } }), /지방 기반/);
  assert.doesNotMatch(renderTeamFactsHtml({ ...base, homeCity: '부산', cityInfo: { home_city: '부산', base: 'mixed' } }), /지방 기반/);
  assert.doesNotMatch(renderTeamFactsHtml({ ...base, homeCity: '서울', cityInfo: { home_city: '서울', base: 'seoul' } }), /지방 기반/);
});

test('지방 씬은 후보 상위 300까지 본다 — 프리셋 카드 숫자 = 졸업(4단계) 뺀 지방 기반 팀 수', async () => {
  const { REGIONAL_DEPTH, countLocalBase } = await import('../../docs/app/team_base.js');
  assert.equal(REGIONAL_DEPTH, 300);
  const rows = [{ team_key: 'a' }, { team_key: 'b' }, { team_key: 'c' }, { team_key: 'd' }];
  const cities = new Map([['a', { home_city: '부산', base: 'local' }], ['b', { home_city: '부산', base: 'local' }],
    ['c', { home_city: '서울', base: 'seoul' }], ['d', { home_city: '부산', base: 'foreign' }]]);
  const stage = new Map([['b', 4]]);
  assert.equal(countLocalBase(rows, cities, k => stage.get(k)), 1);
});

test('지방 씬 도시 칩: 지방 기반 팀을 도시별로 세어 많은 순', async () => {
  const { localCityCounts } = await import('../../docs/app/team_base.js');
  const rows = [{ team_key: 'a' }, { team_key: 'b' }, { team_key: 'c' }, { team_key: 'd' }, { team_key: 'e' }];
  const cities = new Map([['a', { home_city: '부산', base: 'local' }], ['b', { home_city: '거제', base: 'local' }],
    ['c', { home_city: '부산', base: 'local' }], ['d', { home_city: '서울', base: 'seoul' }], ['e', { home_city: '대구', base: 'local' }]]);
  const stage = new Map([['e', 4]]);
  assert.deepEqual(localCityCounts(rows, cities, k => stage.get(k)), [['부산', 2], ['거제', 1]]);
});

test('발굴 결과 막대: 지방 씬일 때만 도시 칩(누르면 그 도시만), 고른 도시는 눌린 상태', async () => {
  const { renderCandResultsBarHtml } = await import('../../docs/app/components/cand_filters.js');
  const st = { cfg: { genre: '', branches: ['공연', '선정·지원', '발매', '큐레이션'], period_days: 0, newcomer_years: 3,
    exclude_famous: true, only_no_outcome: true, limit: 100 },
  candPreset: '', candReleaseMonths: 0, candStage: '', candRegion: 'non_seoul', candMove: '', candQuery: '',
  candCity: '부산', candTier: '', candGenreInf: '', candView: '', validGenres: ['록·밴드'] };
  const html = renderCandResultsBarHtml({ appState: st, regionCities: [['부산', 18], ['거제', 1]] });
  assert.match(html, /data-set-hcity=""[^>]*>전체/);
  assert.match(html, /data-set-hcity="부산"[^>]*aria-pressed="true"[^>]*>부산 18/);
  assert.match(html, /data-set-hcity="거제"[^>]*aria-pressed="false"/);
  assert.doesNotMatch(renderCandResultsBarHtml({ appState: { ...st, candRegion: '' }, regionCities: [['부산', 18]] }), /data-set-hcity/);
});

test('비교 화면 활동 도시 칩: 도시 + 기반 + 최근 2년 비율', async () => {
  const { cityChipNote } = await import('../../docs/app/team_base.js');
  assert.equal(cityChipNote({ home_city: '부산', base: 'local', nights_2y: 25, home_share_2y: 0.36 }), '지방 기반 · 최근 2년 25회 중 36%');
  assert.equal(cityChipNote({ home_city: '서울', base: 'seoul', nights_2y: 12, home_share_2y: 0.92 }), '서울 기반 · 최근 2년 12회 중 92%');
  assert.equal(cityChipNote({ home_city: '대구', base: 'mixed', away_cities_2y: 3, nights_2y: 8, home_share_2y: 0.25 }), '여러 도시 (4곳) · 최근 2년 8회');
  assert.equal(cityChipNote({ home_city: '부산', base: 'foreign' }), '해외 팀');
  assert.equal(cityChipNote({ home_city: '부산', base: '' }), '공연 기록 적음');
  assert.equal(cityChipNote(null), '');
});
