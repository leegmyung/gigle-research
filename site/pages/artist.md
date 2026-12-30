---
title: 아티스트
sidebar_position: 3
---

<script>
	import { afterNavigate } from '$app/navigation';
	import EventList from '$lib/EventList.svelte';
	import { readFavs, writeFavs, toggleFav, formatDay, readQuery, sqlString, sqlList, daysFrom } from '$lib/gigs.js';
	import { base } from '$app/paths';
	import { loadNeighbors, rankByKeys } from '$lib/similar.js';
	import { artistKey, artistQ, artistSimilarKeys, favTeams } from '$lib/stores.js';

	const SIMILAR_SHOWN = 5;
	let similarState = 'idle'; // idle | loading | done | failed

	// 팀마다 페이지를 만들지 않고, 주소 ?team=키 로 이 한 페이지를 돌려 써요.
	afterNavigate(() => {
		const key = readQuery(window.location.search, 'team');
		artistKey.set(key);
		loadSimilar(key);
	});
	// 비슷한 팀: scripts/taste_als.py 가 만든 이웃 파일에서 이 팀 조각만 받아요
	async function loadSimilar(key) {
		artistSimilarKeys.set([]);
		if (!key) return;
		similarState = 'loading';
		const { neighbors, failed } = await loadNeighbors([key], { base });
		artistSimilarKeys.set((neighbors.get(key) ?? []).map(([k]) => k));
		similarState = failed.length ? 'failed' : 'done';
	}
	$: similarTeams = rankByKeys(similar_rows, $artistSimilarKeys, SIMILAR_SHOWN);
	onMount(() => {
		favTeams.set(readFavs(localStorage));
	});
	function toggle() {
		favTeams.update((list) => toggleFav(list, $artistKey));
		writeFavs(localStorage, $favTeams);
	}
	$: teamKey = $artistKey;
	$: q = $artistQ;
	$: favs = $favTeams;
	$: info = Array.from(team_info ?? [])[0];
	$: isFav = favs.includes(teamKey);
	const today = new Date();
	$: nextEv = Array.from(team_events ?? []).filter((e) => daysFrom(today, e.event_date) >= 0);
	$: pastEv = Array.from(team_events ?? []).filter((e) => daysFrom(today, e.event_date) < 0).reverse();
</script>

```sql team_info
select * from gigs.teams where team_key = ${sqlString($artistKey)}
```

```sql team_events
select e.* from gigs.events e
where e.event_id in (select event_id from gigs.event_teams where team_key = ${sqlString($artistKey)})
order by e.event_date
```

```sql team_event_teams
select event_id, team_key, team_name from gigs.event_teams
where event_id in (select event_id from gigs.event_teams where team_key = ${sqlString($artistKey)})
```

```sql similar_rows
-- 빈 날짜는 브라우저 DuckDB에서 1970-01-01로 바뀌어 와서, 있는지는 따로 참/거짓으로 받아요
select team_key, team_name, genre, next_date, (next_date is not null) as has_next from gigs.teams
where team_key in ${sqlList($artistSimilarKeys)}
```

```sql search_hits
select team_key, team_name, genre, gigs_1y, (next_date is not null) as has_next from gigs.teams
where length(trim(${sqlString($artistQ)})) > 0 and (team_name ilike ${sqlString('%' + $artistQ.trim() + '%')} or team_key ilike ${sqlString('%' + $artistQ.trim() + '%')})
order by next_date is null, gigs_1y desc
limit 20
```

<div class="gig-tools">
	<label class="sr-only" for="artist-q">아티스트 검색</label>
	<input id="artist-q" class="gig-input" type="search" placeholder="팀 이름으로 찾아보세요 (예: 실리카겔)" bind:value={$artistQ} />
</div>

{#if q.trim()}
	{#if Array.from(search_hits ?? []).length === 0}
		<p class="gig-empty text-base-content-muted">'{q}'에 맞는 팀이 없어요. 지난 1년 안에 공연이 있었던 팀만 찾을 수 있어요.</p>
	{:else}
		<ul class="gig-list">
			{#each Array.from(search_hits) as t (t.team_key)}
				<li class="gig-row">
					<a data-sveltekit-reload class="font-semibold text-primary" href="/artist?team={encodeURIComponent(t.team_key)}" on:click={() => artistQ.set('')}>{t.team_name}</a>
					<span class="text-sm text-base-content-muted">{t.genre ?? '장르 모름'} · 지난 1년 공연 {t.gigs_1y}번{t.has_next === true ? ' · 다음 공연 있어요' : ''}</span>
				</li>
			{/each}
		</ul>
	{/if}
{:else if teamKey && info}
	<div class="flex flex-wrap items-baseline gap-3 mt-2">
		<h2 class="markdown text-2xl font-bold">{info.team_name}</h2>
		<span class="text-sm text-base-content-muted">{info.genre ?? '장르 모름'} · 지난 1년 공연 {info.gigs_1y}번</span>
		<button type="button" class="gig-chip" class:border-primary={isFav} class:text-primary={isFav} aria-pressed={isFav} on:click={toggle}>
			{isFav ? '★ 내 취향에 담았어요' : '☆ 내 취향에 담기'}
		</button>
	</div>

	<h3 class="markdown">다음 공연</h3>
	<EventList events={nextEv} teams={team_event_teams} highlight={teamKey} empty="잡힌 공연이 아직 없어요." />

	<h3 class="markdown">지난 공연 (최근 1년)</h3>
	<EventList events={pastEv} teams={team_event_teams} highlight={teamKey} limit={20} empty="지난 1년 공연 기록이 없어요." />

	<h3 class="markdown">비슷한 팀</h3>
	{#if similarState === 'failed'}
		<p class="text-sm text-negative">비슷한 팀 자료를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.</p>
	{:else if similarState === 'loading'}
		<p class="text-sm text-base-content-muted">찾는 중이에요…</p>
	{:else if similarTeams.length === 0}
		<p class="gig-empty text-base-content-muted">아직 비슷한 팀을 계산할 만큼 자료가 쌓이지 않았어요.</p>
	{:else}
		<div class="gig-teams">
			{#each similarTeams as t (t.team_key)}
				<a data-sveltekit-reload class="gig-chip" href="/artist?team={encodeURIComponent(t.team_key)}">{t.team_name}{#if t.has_next === true}<span class="text-primary ml-1">· 공연 {formatDay(t.next_date)}</span>{/if}</a>
			{/each}
		</div>
		<p class="text-sm text-base-content-muted">같은 무대·페스티벌·기사·레이블에 함께 나온 기록으로 계산했어요.</p>
	{/if}
{:else if teamKey}
	<p class="gig-empty text-base-content-muted">이 팀의 최근 1년 공연 기록을 찾지 못했어요.</p>
{:else}
	<p class="gig-empty text-base-content-muted">좋아하는 팀을 찾아보세요. 다음 공연과 지난 공연을 한눈에 보여 드려요.</p>
{/if}
