---
title: 내 취향
sidebar_position: 5
---

<script>
	import EventList from '$lib/EventList.svelte';
	import { readFavs, writeFavs, toggleFav, sqlString, sqlList } from '$lib/gigs.js';
	import { base } from '$app/paths';
	import { loadNeighbors, pickSimilar, withWa } from '$lib/similar.js';
	import { favTeams, mineQ, similarKeys } from '$lib/stores.js';

	const PER_FAV = 10; // 고른 팀마다 이웃 앞 10팀
	const MAX_SIMILAR = 80; // SQL에 넘기는 비슷한 팀 수 상한
	let picks = [];
	let similarState = 'idle'; // idle | loading | done | failed

	// 좋아하는 팀은 이 브라우저(localStorage)에만 저장해요. 로그인·서버 저장 없음.
	onMount(() => {
		favTeams.set(readFavs(localStorage));
	});
	function toggle(key) {
		favTeams.update((list) => toggleFav(list, key));
		writeFavs(localStorage, $favTeams);
	}
	$: favs = $favTeams;
	$: loadSimilar(favs);

	// 고른 팀이 바뀔 때마다 비슷한 팀 파일(필요한 조각만)을 다시 받아요
	let loadSeq = 0;
	async function loadSimilar(list) {
		const seq = ++loadSeq;
		if (!list.length) {
			picks = [];
			similarKeys.set([]);
			similarState = 'idle';
			return;
		}
		similarState = 'loading';
		const { neighbors, failed } = await loadNeighbors(list, { base });
		if (seq !== loadSeq) return; // 그새 또 바뀌었으면 버려요
		picks = pickSimilar(neighbors, list, { perFav: PER_FAV }).slice(0, MAX_SIMILAR);
		similarKeys.set(picks.map((p) => p.key));
		similarState = failed.length ? 'failed' : 'done';
	}

	// 공연마다 '좋아하는 ○○와 비슷해요' 한 줄: 그 공연에 선 비슷한 팀 중 점수가 가장 높은 팀의 출처
	$: favName = new Map(Array.from(fav_teams ?? []).map((t) => [t.team_key, t.team_name]));
	$: pickByKey = new Map(picks.map((p) => [p.key, p]));
	$: simTeamsByEvent = Array.from(sim_event_teams ?? []).reduce((m, t) => {
		const p = pickByKey.get(t.team_key);
		if (p && (!m.has(t.event_id) || p.score > m.get(t.event_id).score)) m.set(t.event_id, { ...p, name: t.team_name });
		return m;
	}, new Map());
	// 함수 자체를 반응형으로 둬야 목록이 새 값으로 다시 그려져요
	$: similarNote = (e) => {
		const p = simTeamsByEvent.get(e.event_id);
		return p ? `${p.name} — 좋아하는 ${withWa(favName.get(p.from) ?? p.from)} 비슷해요` : '';
	};
	$: q = $mineQ;
</script>

```sql fav_teams
select team_key, team_name, genre, next_date from gigs.teams where team_key in ${sqlList($favTeams)} order by team_name
```

```sql fav_events
select * from gigs.events
where event_date >= current_date
  and event_id in (select event_id from gigs.event_teams where team_key in ${sqlList($favTeams)})
order by event_date
```

```sql fav_event_teams
select event_id, team_key, team_name from gigs.event_teams
where event_id in (select event_id from gigs.event_teams where team_key in ${sqlList($favTeams)} and event_date >= current_date)
```

```sql sim_events
select * from gigs.events
where event_date >= current_date
  and event_id in (select event_id from gigs.event_teams where team_key in ${sqlList($similarKeys)})
  and event_id not in (select event_id from gigs.event_teams where team_key in ${sqlList($favTeams)})
order by event_date
```

```sql sim_event_teams
select event_id, team_key, team_name from gigs.event_teams
where event_id in (select event_id from gigs.event_teams where team_key in ${sqlList($similarKeys)} and event_date >= current_date)
```

```sql pick_hits
select team_key, team_name, genre from gigs.teams
where length(trim(${sqlString($mineQ)})) > 0 and team_name ilike ${sqlString('%' + $mineQ.trim() + '%')}
order by next_date is null, gigs_1y desc
limit 10
```

좋아하는 팀을 고르면 그 팀의 다가오는 공연을 모아 보여 드려요. 고른 팀은 **이 브라우저에만** 저장돼요.

<div class="gig-tools">
	<label class="sr-only" for="pick-q">팀 고르기</label>
	<input id="pick-q" class="gig-input" type="search" placeholder="좋아하는 팀 이름을 찾아 담아 보세요" bind:value={$mineQ} />
</div>

{#if q.trim()}
	<div class="gig-teams mb-4">
		{#each Array.from(pick_hits ?? []) as t (t.team_key)}
			<button type="button" class="gig-chip" class:border-primary={favs.includes(t.team_key)} class:text-primary={favs.includes(t.team_key)} aria-pressed={favs.includes(t.team_key)} on:click={() => toggle(t.team_key)}>
				{favs.includes(t.team_key) ? '★' : '＋'} {t.team_name}
			</button>
		{:else}
			<span class="text-sm text-base-content-muted">맞는 팀이 없어요.</span>
		{/each}
	</div>
{/if}

<h3 class="markdown">고른 팀 {favs.length}</h3>
{#if favs.length === 0}
	<p class="gig-empty text-base-content-muted">아직 고른 팀이 없어요. 위에서 찾아 담거나, 아티스트 화면에서 '☆ 내 취향에 담기'를 눌러 주세요.</p>
{:else}
	<div class="gig-teams">
		{#each Array.from(fav_teams ?? []) as t (t.team_key)}
			<span class="gig-chip">
				<a data-sveltekit-reload href="/artist?team={encodeURIComponent(t.team_key)}">{t.team_name}</a>
				<button type="button" class="ml-1 text-base-content-muted" aria-label="{t.team_name} 빼기" on:click={() => toggle(t.team_key)}>×</button>
			</span>
		{/each}
	</div>

	<h3 class="markdown">다가오는 공연</h3>
	<EventList events={fav_events} teams={fav_event_teams} empty="고른 팀의 잡힌 공연이 아직 없어요." />
{/if}

{#if favs.length > 0}
	<h3 class="markdown">비슷한 팀의 다가오는 공연</h3>
	{#if similarState === 'failed'}
		<p class="text-sm text-negative">비슷한 팀 자료 일부를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.</p>
	{/if}
	{#if similarState === 'loading'}
		<p class="text-sm text-base-content-muted">비슷한 팀을 찾는 중이에요…</p>
	{:else}
		<p class="text-sm text-base-content-muted">고른 팀과 같은 무대·페스티벌·기사·레이블에 자주 함께 나온 팀이에요.</p>
		<EventList events={sim_events} teams={sim_event_teams} note={similarNote} limit={30} empty="비슷한 팀의 잡힌 공연이 아직 없어요." />
	{/if}
{/if}
