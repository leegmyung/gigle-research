---
title: 공연장
sidebar_position: 4
---

<script>
	import { afterNavigate } from '$app/navigation';
	import EventList from '$lib/EventList.svelte';
	import { readQuery, sqlString } from '$lib/gigs.js';
	import MajorToggle from '$lib/MajorToggle.svelte';
	import { showMajor, venueKey as venueKeyStore, venueQ } from '$lib/stores.js';

	// 공연장마다 페이지를 만들지 않고, 주소 ?v=키 로 이 한 페이지를 돌려 써요.
	afterNavigate(() => {
		venueKeyStore.set(readQuery(window.location.search, 'v'));
	});
	$: venueKey = $venueKeyStore;
	$: info = Array.from(venue_info ?? [])[0];
</script>

```sql venue_info
select * from gigs.venues where venue_key = ${sqlString($venueKeyStore)}
```

```sql venue_next
select * from gigs.events where venue_key = ${sqlString($venueKeyStore)} and event_date >= current_date order by event_date
```

```sql venue_next_teams
select t.event_id, t.team_key, t.team_name from gigs.event_teams t
where t.venue_key = ${sqlString($venueKeyStore)} and t.event_date >= current_date
```

```sql venue_regulars
select team_key, team_name, count(distinct event_date) as nights
from gigs.event_teams
where venue_key = ${sqlString($venueKeyStore)} and event_date < current_date
group by all
order by nights desc, team_name
limit 12
```

```sql venue_list
select venue_key, venue_name, sido, district, upcoming_nights, nights_1y
from gigs.venues
where (${$showMajor} or is_indie)
  and (length(trim(${sqlString($venueQ)})) = 0 or venue_name ilike ${sqlString('%' + $venueQ.trim() + '%')} or coalesce(district, '') ilike ${sqlString('%' + $venueQ.trim() + '%')})
order by upcoming_nights desc, nights_1y desc
limit 30
```

{#if venueKey && info}
	<div class="flex flex-wrap items-baseline gap-3 mt-2">
		<h2 class="markdown text-2xl font-bold">{info.venue_name}</h2>
		<span class="text-sm text-base-content-muted">{[info.sido, info.district].filter(Boolean).join(' ') || '지역 모름'} · 지난 1년 공연한 날 {info.nights_1y}일</span>
		<a data-sveltekit-reload class="text-sm text-primary" href="/venue">← 공연장 목록</a>
	</div>

	<h3 class="markdown">다음 공연</h3>
	<EventList events={venue_next} teams={venue_next_teams} showVenue={false} limit={30} empty="잡힌 공연이 아직 없어요." />

	<h3 class="markdown">자주 서는 팀 (최근 1년)</h3>
	{#if Array.from(venue_regulars ?? []).length === 0}
		<p class="gig-empty text-base-content-muted">기록이 아직 없어요.</p>
	{:else}
		<div class="gig-teams">
			{#each Array.from(venue_regulars) as t (t.team_key)}
				<a data-sveltekit-reload class="gig-chip" href="/artist?team={encodeURIComponent(t.team_key)}">{t.team_name} <span class="text-base-content-muted">{t.nights}</span></a>
			{/each}
		</div>
	{/if}
{:else}
	{#if venueKey}
		<p class="text-sm text-negative">이 공연장의 최근 1년 기록을 찾지 못했어요.</p>
	{/if}
	<p>공연이 잡힌 곳부터 보여 드려요. 이름이나 구 이름으로 찾을 수 있어요.</p>
	<div class="gig-tools">
		<label class="sr-only" for="venue-q">공연장 검색</label>
		<input id="venue-q" class="gig-input" type="search" placeholder="공연장·구 이름 (예: 마포구)" bind:value={$venueQ} />
		<MajorToggle />
	</div>
	<ul class="gig-list">
		{#each Array.from(venue_list ?? []) as v (v.venue_key)}
			<li class="gig-row">
				<a data-sveltekit-reload class="font-semibold text-primary" href="/venue?v={encodeURIComponent(v.venue_key)}">{v.venue_name}</a>
				<span class="text-sm text-base-content-muted">{[v.sido, v.district].filter(Boolean).join(' ') || '지역 모름'} · 앞으로 {v.upcoming_nights}일 · 지난 1년 {v.nights_1y}일</span>
			</li>
		{/each}
	</ul>
{/if}
