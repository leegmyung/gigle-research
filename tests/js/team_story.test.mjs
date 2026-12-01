// 팀 페이지 '지금까지' 타임라인 · 최근 공연(KOPIS·지방) · 사건 줄 출처 꼬리표 (docs/app/team_story.js) (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { firstReleaseFromTimeline, isFreshSourceRow, recentGigRows, recentGigsHtml, signalTagHtml, storyHtml, storyPoints } from '../../docs/app/team_story.js';
import { roleBadgeHtml } from '../../docs/app/ui.js';
import { briefItems, releaseWeekSql, weekReleases } from '../../docs/app/home_brief.js';

const SIGNALS = [
  { branch: '공연', source: 'indistreet', signal_date: '2025-03-01', venue: '클럽FF' },
  { branch: '발매', source: 'bugs', signal_date: '2024-11-20' },
  { branch: '발매', source: 'melon', signal_date: '2025-06-01' },
  { branch: '선정·지원', source: 'hello_rookie', program: 'hello_rookie_applicant', program_label: 'hello_rookie_applicant', signal_date: '2025-04-10', role: 'pending' },
  { branch: '선정·지원', source: 'x', program: 'band_discovery', signal_date: '2025-09-01' },
  { branch: '큐레이션', source: 'izm', signal_date: '2025-05-05' },
  { branch: '공연', source: 'kopis', signal_date: '2026-10-02', venue: '부산 KT&G 상상마당' },
];
const OUTCOMES = [{ announced_date: '2026-03-09', program_label: '헬로루키 결선', counted: true }];
const EVENTS = [{ kind: 'big_venue_first', date: '2026-02-01', detail: '롤링홀' }, { kind: 'festival_first', date: '2026-08-01', detail: '부산록페' }];

test('지금까지: 처음 일어난 일만 날짜순 점으로', () => {
  const pts = storyPoints({ timeline: SIGNALS, outcomes: OUTCOMES, events: EVENTS });
  assert.deepEqual(pts.map(p => p.label), ['첫 발매', '첫 공연', '첫 응모', '첫 매거진 소개', '첫 선정·지원', '첫 큰 무대', '첫 수상·선정', '첫 페스티벌']);
  assert.deepEqual(pts.map(p => p.date), ['2024-11-20', '2025-03-01', '2025-04-10', '2025-05-05', '2025-09-01', '2026-02-01', '2026-03-09', '2026-08-01']);
  assert.match(pts[0].detail, /벅스/);
  assert.equal(pts[2].detail, '헬로루키 응모');   // 이름 칸이 코드 그대로여도 읽기 쉬운 이름
  assert.ok(pts.length <= 8);
});

test('지금까지: 기록이 없는 종류는 빠지고, 2개 미만이면 그림 없이 빈 글자', () => {
  assert.deepEqual(storyPoints({ timeline: [SIGNALS[0]], outcomes: [], events: [] }).map(p => p.label), ['첫 공연']);
  assert.equal(storyHtml(storyPoints({ timeline: [SIGNALS[0]] }), 'a'), '');
  const html = storyHtml(storyPoints({ timeline: SIGNALS, outcomes: OUTCOMES, events: EVENTS }), '포져군단');
  assert.match(html, /지금까지/);
  assert.equal((html.match(/class="story-pt/g) || []).length, 8);
  assert.match(html, /href="#\/team\/%ED%8F%AC%EC%A0%B8%EA%B5%B0%EB%8B%A8\/events"/);   // 눌러서 사건 탭
});

test('최근 공연: 날짜 최신순, KOPIS 꼬리표, 서울 밖은 지방 강조', () => {
  const rows = recentGigRows(SIGNALS, new Map([['클럽FF', '서울'], ['부산 KT&G 상상마당', '부산']]));
  assert.deepEqual(rows.map(r => [r.date, r.isKopis, r.isLocal, r.city]), [['2026-10-02', true, true, '부산'], ['2025-03-01', false, false, '서울']]);
  const html = recentGigsHtml(rows);
  assert.match(html, /KOPIS/);
  assert.match(html, /gig-city-chip is-local/);
  assert.equal(recentGigsHtml([]), '');
});

test('사건 줄 출처 꼬리표: 벅스·KOPIS 등 출처 이름, 응모는 응모로', () => {
  assert.match(signalTagHtml({ branch: '발매', source: 'bugs' }), /벅스/);
  assert.match(signalTagHtml({ branch: '선정·지원', source: 'hello_rookie', program: 'hello_rookie_applicant' }), />응모</);
  assert.match(signalTagHtml({ branch: '공연', source: 'kopis' }), /KOPIS/);
  assert.equal(signalTagHtml({ branch: '공연', source: '' }), '');
});

test('홈 브리핑: 이번 주 새로 발매한 상위 후보 한 줄', () => {
  const items = briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [] }, releases: [
    { team_key: 'a', name: '에이', date: '2026-11-27', rank: 3 }, { team_key: 'b', name: '비', date: '2026-11-25', rank: 40 },
  ] });
  const rel = items.find(i => i.kind === 'release');
  assert.ok(rel);
  assert.match(rel.text, /이번 주 새로 발매한 상위 후보 2팀/);
  assert.match(rel.text, /에이/);
  assert.ok(rel.evidence.href && rel.go.href);
  assert.equal(briefItems({ alerts: { alerts: [] }, health: { ok: true, issues: [] }, releases: [] }).some(i => i.kind === 'release'), false);
});

test('지금까지: 사건 별점이 아직 없으면 큰 공연장(L·XL) 첫 공연으로 첫 큰 무대를 대신 찾음', () => {
  const tiers = new Map([['롤링홀', 'L'], ['클럽FF', 'S']]);
  const tl = [...SIGNALS, { branch: '공연', source: 'indistreet', signal_date: '2026-01-15', venue: '롤링홀' }];
  const pts = storyPoints({ timeline: tl, outcomes: [], events: null, tiers });
  assert.deepEqual(pts.find(p => p.key === 'big_venue'), { key: 'big_venue', label: '첫 큰 무대', date: '2026-01-15', detail: '롤링홀' });
  // 사건 별점이 있으면 그쪽이 우선 (같은 규칙으로 만든 기록)
  assert.equal(storyPoints({ timeline: tl, events: EVENTS, tiers }).find(p => p.key === 'big_venue').date, '2026-02-01');
});

test('홈 브리핑 이번 주 발매: 기준일 전 7일 발매 SQL(날짜 형식 검사) · 상위 후보와 겹치는 팀만, 순위순', () => {
  const sql = releaseWeekSql('2026-11-28');
  assert.match(sql, /branch = '발매'/);
  assert.match(sql, /DATE '2026-11-28' - INTERVAL 7 DAY/);
  assert.equal(releaseWeekSql("2026-11-28'; DROP"), '');   // 이상한 기준일이면 묻지 않음
  const rank = new Map([['a', { rank: 5, display_name: '에이' }], ['b', { rank: 1, display_name: '비' }]]);
  const out = weekReleases([{ team_key: 'a', date: '2026-11-27' }, { team_key: 'x', date: '2026-11-26' }, { team_key: 'b', date: '2026-11-25' }], rank);
  assert.deepEqual(out.map(r => [r.team_key, r.name, r.rank]), [['b', '비', 1], ['a', '에이', 5]]);
  assert.deepEqual(weekReleases(null, rank), []);
});

test('사건 줄: 꼬리표가 이름과 같으면 생략, 발매·응모·KOPIS 줄은 검증 대기라고 그대로 표시', () => {
  assert.equal(signalTagHtml({ branch: '발매', source: 'bugs', baseName: '벅스 신보' }), '');
  assert.match(signalTagHtml({ branch: '선정·지원', program: 'hello_rookie_applicant', baseName: '헬로루키 응모' }), />응모</);   // 응모는 종류 표시라 남김
  assert.equal(isFreshSourceRow({ branch: '발매', source: 'bugs' }), true);
  assert.equal(isFreshSourceRow({ branch: '공연', source: 'kopis' }), true);
  assert.equal(isFreshSourceRow({ branch: '선정·지원', program: 'hello_rookie_applicant' }), true);
  assert.equal(isFreshSourceRow({ branch: '공연', source: 'indistreet' }), false);
  assert.match(roleBadgeHtml('pending', { context: 'timeline', showPending: true }), />검증 대기</);
  assert.match(roleBadgeHtml('pending', { context: 'timeline' }), />참고</);   // 다른 줄은 그대로
});

test('최근 공연: 공연장이 비었거나 미정이면 출처 이름을 흐리게', () => {
  const rows = recentGigRows([{ branch: '공연', source: 'instagram', signal_date: '2026-09-06', venue: '공연장 미정' }], new Map());
  assert.equal(rows[0].venue, '');
  assert.match(recentGigsHtml(rows), /인스타그램/);
});

test('팀 요약 첫 문장: 점수 숫자는 머리·점수 칸에 이미 있으니 되풀이하지 않고 근거만 (2026-11-29 한 바퀴 점검)', async () => {
  const { summarizeWhyTeam } = await import('../../docs/app/ui.js');
  const lines = summarizeWhyTeam({ scored: { display_name: '칩 포스트 갱', score: 7.58, parts: [] }, profile: null, timeline: [], precedents: [] });
  assert.doesNotMatch(lines[0], /7\.58/);
  assert.match(lines[0], /^칩 포스트 갱의 점수 근거/);
});

test('머리 띠 첫 발매 빈칸 보충: 프로필에 없으면 신호 중 가장 이른 발매 날짜 (2026-12-01 — 지금까지 줄엔 있는데 머리엔 — 이던 것)', () => {
  const tl = [
    { branch: '공연', signal_date: '2024-03-01' },
    { branch: '발매', signal_date: '2024-07-10' },
    { branch: '발매', signal_date: '2024-05-02' },
  ];
  assert.equal(firstReleaseFromTimeline(tl), '2024-05-02');
  assert.equal(firstReleaseFromTimeline([{ branch: '공연', signal_date: '2024-03-01' }]), '');
  assert.equal(firstReleaseFromTimeline(null), '');
});
