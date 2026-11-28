// 공연장 페이지 완성도(2026-11-29): '여기서 첫 무대를 연 신인이 어디까지'(기성 뺌·첫 발매 모름 따로) · 출연 팀 기본 순서 · 근거 링크 — node --test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { venueQuestions } from '../../docs/app/insight_text.js';
import { sortVenueTeams, venueSourcesHtml } from '../../docs/app/views/venue_tables.js';

test('어디까지 갔나: 첫 발매 아는 신인 → 큰 공연장·수상·선정, 첫 발매 모르는 팀은 따로, 기성 팀은 뺀 수', () => {
  const p = {
    tier: 'S', teams_1y: 10, later_winners_total: 0, after: [], top_candidates: [],
    debut_path: { newcomers: 12, newcomers_big: 4, newcomers_won: 2, unknown: 30, unknown_big: 3, unknown_won: 1, established: 5,
      examples: [{ team_key: 'a', name: '에이', big_venue: '롤링홀' }, { team_key: 'b', name: '비', big_venue: null, outcome: '헬로루키' }] },
  };
  const went = venueQuestions(p, { tierOf: new Map() })[1].a;
  assert.match(went, /여기서 첫 무대를 연 신인 12팀 중 큰 공연장 4팀 · 수상·선정 2팀/);
  assert.match(went, /에이\(롤링홀\)/);
  assert.match(went, /비\(헬로루키\)/);
  assert.match(went, /첫 발매 모르는 팀 30팀은 따로/);
  assert.match(went, /기성 5팀 뺌/);
});

test('출연 팀 기본 순서: 지금 후보 먼저(점수 높은 순), 그다음 공연 많은 순', () => {
  const rows = [
    { team_key: 'x', gigs: 30, score: null }, { team_key: 'c', gigs: 2, score: 4.1 },
    { team_key: 'y', gigs: 50, score: null }, { team_key: 'd', gigs: 1, score: 6.0 },
  ];
  assert.deepEqual(sortVenueTeams(rows).map(r => r.team_key), ['d', 'c', 'y', 'x']);
});

test('근거 링크: 공식 인스타·인디고·KOPIS 등 출처 링크, 없으면 빈 글자', () => {
  const html = venueSourcesHtml([{ url: 'https://www.instagram.com/clubaor/', note: '공연장 공식 인스타그램' },
    { url: 'https://www.indiego.co.kr/venues/39-aor', note: '인디고 공연장 페이지' }]);
  assert.match(html, /href="https:\/\/www\.instagram\.com\/clubaor\/"[^>]*>공연장 공식 인스타그램/);
  assert.match(html, /rel="noopener noreferrer"/);
  assert.equal(venueSourcesHtml([]), '');
  assert.equal(venueSourcesHtml([{ url: 'javascript:alert(1)', note: 'x' }]), '');
});

// 품질 기준 꼬리표(출처·확인 날짜·확신도) — docs/metadata_quality.md
import { qualityTagText } from '../../docs/app/views/venue_tables.js';

test('꼬리표 글자: 확인 날짜 · 확신도(쉬운 말), 없으면 \'확인 날짜 없음\'', () => {
  assert.equal(qualityTagText({ checked: '2026-11-29', confidence: 'high' }), '확인 2026-11-29 · 확신도 높음');
  assert.equal(qualityTagText({ checked: '2026-11-28', confidence: 'mid' }), '확인 2026-11-28 · 확신도 보통');
  assert.equal(qualityTagText({ checked: null, confidence: 'low' }), '확인 날짜 없음 · 확신도 낮음');
  assert.equal(qualityTagText({}), '확인 날짜 없음');
});
