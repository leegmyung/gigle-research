// 첫 진입에 받을 파일 고르기 — docs/app/boot_files.js · docs/app/venue_tiers.js venueMetaFromIndex
import test from 'node:test';
import assert from 'node:assert/strict';
import { signalsParquetOk, appSlimOk, needsFullData, slimPaths } from '../../docs/app/boot_files.js';
import { venueMetaFromIndex } from '../../docs/app/venue_tiers.js';

test('signals Parquet: 행 수가 meta.rows.signals 와 같을 때만 읽는다', () => {
  assert.equal(signalsParquetOk({ rows: { signals: 62079 }, extras_rows: { 'signals.parquet': 62079 } }), true);
  assert.equal(signalsParquetOk({ rows: { signals: 62079 }, extras_rows: { 'signals.parquet': 61000 } }), false, '낡은 Parquet');
  assert.equal(signalsParquetOk({ rows: { signals: 62079 }, extras_rows: {} }), false, '목록에 없음');
  assert.equal(signalsParquetOk({ rows: { signals: 0 }, extras_rows: { 'signals.parquet': 0 } }), false, '빈 표');
  assert.equal(signalsParquetOk(null), false);
  assert.equal(signalsParquetOk({ extras_rows: { 'signals.parquet': 5 } }), false, 'rows 없음');
});

test('venue_index.json → 크기·도시 표 (팀 공연 탭)', () => {
  const m = venueMetaFromIndex({ as_of: 'x', venues: { 'Club FF': { city: '서울', tier: 'M' }, 부산홀: { city: '부산' }, 이상: { tier: 'Q' } } });
  assert.deepEqual([...m.tiers.entries()], [['Club FF', 'M']]);
  assert.deepEqual([...m.cities.entries()], [['Club FF', '서울'], ['부산홀', '부산']]);
  assert.equal(venueMetaFromIndex(null), null);
  assert.equal(venueMetaFromIndex({ venues: [] }), null);
});

// 앱 날씬한 파일 (scripts/app_slim_data.py → meta.app_slim)
const SLIM_META = {
  generated_at: 'G1', data_end: '2026-11-29', rows: { signals: 10, teams: 5, links: 4 },
  app_slim: {
    source_generated_at: 'G1', data_end: '2026-11-29', newcomer_years: 3, valid_genres: ['록'],
    rows: { signals_core: 7, signals_rest: 3, teams_core: 4, teams_rest: 1, links_core: 1, links_rest: 3 },
  },
};

test('날씬한 파일: 같은 랩 데이터로 만들었고 core+rest = 전체 행 수일 때만', () => {
  assert.equal(appSlimOk(SLIM_META), true);
  assert.equal(appSlimOk({ ...SLIM_META, generated_at: 'G2' }), false, '옛 날씬한 파일');
  assert.equal(appSlimOk({ ...SLIM_META, rows: { ...SLIM_META.rows, signals: 11 } }), false, '행 수 안 맞음');
  assert.equal(appSlimOk({ ...SLIM_META, data_end: '2026-11-30' }), false, '기준일 다름');
  assert.equal(appSlimOk({ ...SLIM_META, app_slim: undefined }), false);
  assert.equal(appSlimOk(null), false);
});

test('받을 파일 주소: 날씬하면 lab/data/app/*_core, 아니면 전체', () => {
  assert.deepEqual(slimPaths(true), { signals: 'lab/data/app/signals_core.csv', teams: 'lab/data/app/teams_core.csv', links: 'lab/data/app/links_core.csv' });
  assert.deepEqual(slimPaths(false), { signals: 'lab/data/signals.csv', teams: 'lab/data/teams.csv', links: 'lab/data/links.csv' });
});

test('나머지(rest)가 필요한 화면: 홈·발굴·차트·공연장·알림·도움말은 기본 설정이면 필요 없음', () => {
  const base = { asOf: '2026-11-29', dataEnd: '2026-11-29', newcomerYears: 3, slimNewcomerYears: 3 };
  for (const r of ['today', 'candidates', 'charts', 'venues', 'venue', 'alerts', 'help']) {
    assert.equal(needsFullData(r, base), false, r);
  }
  for (const r of ['team', 'watchlist', 'verify', 'backtest', 'quality', 'sql', 'search', 'compare', 'review', 'mystery']) {
    assert.equal(needsFullData(r, base), true, r);
  }
  assert.equal(needsFullData('candidates', { ...base, asOf: '2024-01-01' }), true, '과거 기준일 — 오래된 팀이 신인이 됨');
  assert.equal(needsFullData('candidates', { ...base, newcomerYears: 5 }), true, '신인 기준을 늘림');
  assert.equal(needsFullData('candidates', { ...base, newcomerYears: 2 }), false, '줄이는 건 괜찮음');
});
