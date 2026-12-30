// 새 공연 찾기 앱(site/) — '비슷한 팀' 파일(docs/data/similar/<sha1 앞 2글자>.json, scripts/taste_als.py) 읽기 도우미 (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { shardOf, similarDir, loadNeighbors, pickSimilar, rankByKeys, withWa } from '../../site/components/similar.js';

test('shardOf: 팀 키(UTF-8) sha1 16진수 앞 2글자 — 파이썬 쪽(taste_als.shard_of)과 같음', async () => {
  assert.equal(await shardOf('새소년'), 'ab');
  assert.equal(await shardOf('rb'), '3f');
  assert.equal(await shardOf('실리카겔'), '02');
});

test('similarDir: 앱 주소(/저장소/gigs) 옆 data/similar', () => {
  assert.equal(similarDir('/gigle-research/gigs'), '/gigle-research/data/similar');
  assert.equal(similarDir('/gigle-research/gigs/'), '/gigle-research/data/similar');
  assert.equal(similarDir(''), '/data/similar');
});

test('loadNeighbors: 조각 파일은 한 번씩만 받고, 없는 팀은 빈 목록', async () => {
  const calls = [];
  const files = {
    '/r/data/similar/ab.json': { '새소년': [['실리카겔', 0.96]] },
    '/r/data/similar/02.json': { '실리카겔': [['글렌체크', 0.967], ['새소년', 0.96]] },
  };
  const fetchFn = async url => {
    calls.push(url);
    return { ok: url in files, status: url in files ? 200 : 404, json: async () => files[url] };
  };
  const { neighbors, failed } = await loadNeighbors(['새소년', '실리카겔', '실리카겔'], { base: '/r/gigs', fetchFn });
  assert.deepEqual(neighbors.get('실리카겔'), [['글렌체크', 0.967], ['새소년', 0.96]]);
  assert.deepEqual(neighbors.get('새소년'), [['실리카겔', 0.96]]);
  assert.equal(calls.length, 2);
  assert.deepEqual(failed, []);
});

test('loadNeighbors: 받기 실패한 조각은 failed 에 남기고 나머지는 계속', async () => {
  const fetchFn = async url => {
    if (url.endsWith('/ab.json')) throw new Error('network');
    return { ok: false, status: 404, json: async () => ({}) };
  };
  const { neighbors, failed } = await loadNeighbors(['새소년', 'rb'], { base: '/r/gigs', fetchFn });
  assert.deepEqual(neighbors.get('새소년'), []);
  assert.deepEqual(neighbors.get('rb'), []);
  assert.deepEqual(failed.sort(), ['3f', 'ab']);
});

test('pickSimilar: 고른 팀은 빼고, 겹치면 점수 높은 쪽의 출처를 남기고, 팀마다 앞 N개', () => {
  const neighbors = new Map([
    ['a', [['x', 0.9], ['b', 0.8], ['y', 0.5], ['z', 0.4]]],
    ['b', [['y', 0.7], ['a', 0.6]]],
  ]);
  const got = pickSimilar(neighbors, ['a', 'b'], { perFav: 3 });
  assert.deepEqual(got, [
    { key: 'x', from: 'a', score: 0.9 },
    { key: 'y', from: 'b', score: 0.7 },
  ]);
  assert.deepEqual(pickSimilar(new Map(), ['a']), []);
});

test('rankByKeys: 이웃 순서대로 표에 있는 팀만 앞 n개', () => {
  const rows = [{ team_key: 'c' }, { team_key: 'a' }, { team_key: 'b' }];
  assert.deepEqual(rankByKeys(rows, ['b', 'z', 'a', 'c'], 2).map(r => r.team_key), ['b', 'a']);
  assert.deepEqual(rankByKeys(null, ['a'], 5), []);
});

test("withWa: 받침 있으면 '과', 없으면 '와'(한글이 아니면 '와')", () => {
  assert.equal(withWa('실리카겔'), '실리카겔과');
  assert.equal(withWa('새소년'), '새소년과');
  assert.equal(withWa('아도이'), '아도이와');
  assert.equal(withWa('ADOY'), 'ADOY와');
});
