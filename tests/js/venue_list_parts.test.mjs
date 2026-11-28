// 공연장 목록 완성도(2026-11-29): 지역 칩 · 폐업 기본 숨김 · 앞으로 14일 우리 후보가 서는 무대 — node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  isClosedVenue, regionChipsHtml, regionCounts, regionOfVenue, soonCandidateStages, soonStagesHtml,
} from '../../docs/app/views/venue_list_parts.js';

const VENUES = [
  { name: 'Club 빵', city: '서울', status: 'open' },
  { name: '롤링홀', city: '서울' },
  { name: '오방가르드', city: '부산' },
  { name: '수원 어딘가', city: '수원' },
  { name: '문 닫은 곳', city: '서울', status: 'closed' },
  { name: '쉬는 곳', city: '대구', status: 'paused' },
  { name: '도시 모름', city: '' },
];

test('지역: 도시 → 시·도 (수원 → 경기), 모르면 \'지역 모름\'', () => {
  assert.equal(regionOfVenue(VENUES[3]), '경기');
  assert.equal(regionOfVenue(VENUES[6]), '지역 모름');
  const counts = regionCounts(VENUES);
  assert.deepEqual(counts[0], ['서울', 3]);                // 많은 순
  assert.equal(counts[counts.length - 1][0], '지역 모름'); // 모름은 맨 뒤
});

test('지역 칩: 전체 + 시·도마다 수, 고른 칩은 눌림 표시', () => {
  const html = regionChipsHtml(regionCounts(VENUES), '부산');
  assert.match(html, /data-vl-region=""/);
  assert.match(html, /data-vl-region="부산"[^>]*aria-pressed="true"/);
  assert.match(html, /서울 <span[^>]*>3<\/span>/);
});

test('폐업·휴업은 닫힌 곳', () => {
  assert.equal(isClosedVenue({ status: 'closed' }), true);
  assert.equal(isClosedVenue({ status: 'paused' }), true);
  assert.equal(isClosedVenue({ status: 'open' }), false);
  assert.equal(isClosedVenue({}), false);
});

const EVENTS = [
  { signal_date: '2026-12-01', venue: 'Club 빵', candidateTeams: [{ team_key: 'a', display_name: '에이', rank: 40 }], otherTeams: [{ team_key: 'x' }], hasCandidate: true, bestRank: 40, totalTeams: 2 },
  { signal_date: '2026-12-05', venue: '롤링홀', candidateTeams: [{ team_key: 'b', display_name: '비', rank: 3 }, { team_key: 'c', display_name: '씨', rank: 90 }], otherTeams: [], hasCandidate: true, bestRank: 3, totalTeams: 2 },
  { signal_date: '2026-12-20', venue: '먼 곳', candidateTeams: [{ team_key: 'd', display_name: '디', rank: 1 }], otherTeams: [], hasCandidate: true, bestRank: 1, totalTeams: 1 },
  { signal_date: '2026-12-02', venue: '후보 없음', candidateTeams: [], otherTeams: [{ team_key: 'y' }], hasCandidate: false, bestRank: Infinity, totalTeams: 1 },
  { signal_date: '2026-11-20', venue: '지난 공연', candidateTeams: [{ team_key: 'e', display_name: '이', rank: 2 }], otherTeams: [], hasCandidate: true, bestRank: 2, totalTeams: 1 },
];

test('앞으로 14일 우리 후보가 서는 무대: 기준일 다음 날~14일, 후보 있는 공연만, 후보 순위 순', () => {
  const got = soonCandidateStages(EVENTS, '2026-11-29', 14);
  assert.deepEqual(got.map(e => e.venue), ['롤링홀', 'Club 빵']);   // 12/20 은 14일 밖, 11/20 은 지남
});

test('무대 표: 날짜·공연장 링크·후보(순위)·함께 서는 팀 수', () => {
  const html = soonStagesHtml(soonCandidateStages(EVENTS, '2026-11-29', 14), { profiles: { 롤링홀: { city: '서울', tier: 'L' } } });
  assert.match(html, /href="#\/venue\/%EB%A1%A4%EB%A7%81%ED%99%80"/);
  assert.match(html, /비<\/a> <span[^>]*>#3<\/span>/);
  assert.match(html, /12\/05/);
  assert.ok(html.indexOf('롤링홀') < html.indexOf('Club 빵'));
  assert.equal(soonStagesHtml([]), '');
});

test('14일 후보 무대: 지방(서울 밖) 공연장은 지역 꼬리표를 강조', () => {
  const ev = [{ signal_date: '2026-12-03', venue: '오방가르드', candidateTeams: [{ team_key: 'a', display_name: '에이', rank: 5 }], otherTeams: [], hasCandidate: true, bestRank: 5, totalTeams: 1 },
    { signal_date: '2026-12-04', venue: 'Club FF', candidateTeams: [{ team_key: 'b', display_name: '비', rank: 9 }], otherTeams: [], hasCandidate: true, bestRank: 9, totalTeams: 1 }];
  const html = soonStagesHtml(ev, { profiles: { 오방가르드: { city: '부산', tier: 'S' }, 'Club FF': { city: '서울', tier: 'M' } } });
  assert.match(html, /<span class="vl-region-tag is-regional"[^>]*>부산<\/span>/);
  assert.doesNotMatch(html, /vl-region-tag is-regional[^>]*>서울/);
});
