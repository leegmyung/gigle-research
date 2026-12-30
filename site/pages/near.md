---
title: 내 근처
sidebar_position: 2
---

<script>
	import { base } from '$app/paths';
	import EventList from '$lib/EventList.svelte';
	import { sortByDistance } from '$lib/gigs.js';
	import MajorToggle from '$lib/MajorToggle.svelte';
	import { nearOrigin, showMajor } from '$lib/stores.js';
	const NEAR_ZOOM = 13; // 위치를 고르면 지도를 이만큼 당겨서 그 근처를 보여 줘요

	const AREA_KEY = 'gigle.area';
	let geoState = 'idle'; // idle | asking | denied | unsupported
	let areaName = '';

	function useMyLocation() {
		if (!('geolocation' in navigator)) {
			geoState = 'unsupported';
			return;
		}
		geoState = 'asking';
		navigator.geolocation.getCurrentPosition(
			(pos) => {
				geoState = 'idle';
				areaName = '';
				nearOrigin.set({ lat: pos.coords.latitude, lon: pos.coords.longitude, label: '지금 위치' });
			},
			() => {
				geoState = 'denied';
			},
			{ enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 }
		);
	}

	function pickArea(name) {
		areaName = name;
		const a = areaRows.find((x) => x.area === name);
		nearOrigin.set(a ? { lat: Number(a.lat), lon: Number(a.lon), label: a.area } : null);
		try {
			localStorage.setItem(AREA_KEY, name);
		} catch (err) {
			console.warn('동네를 기억하지 못했어요', err);
		}
	}

	let savedArea = '';
	onMount(() => {
		try {
			savedArea = localStorage.getItem(AREA_KEY) ?? '';
		} catch {
			savedArea = '';
		}
	});
	// 저장해 둔 동네가 있으면 동네 목록이 뜬 뒤에 한 번 적용
	$: areaRows = Array.from(areas ?? []);
	$: if (savedArea && areaRows.length) {
		const name = savedArea;
		savedArea = '';
		pickArea(name);
	}

	const NEAR_KM = 10; // 이보다 멀면 '가까운 공연 없음' 안내
	$: nearby = sortByDistance(upcoming, origin);
	$: origin = $nearOrigin;
	// 위치가 바뀌면 지도를 다시 그려 그 위치를 가운데로 둬요
	$: mapKey = origin ? `${origin.lat},${origin.lon}` : 'all';
</script>

```sql areas
select area, sido, district, lat, lon, venue_count from gigs.areas order by sido, district
```

```sql upcoming
select * from gigs.events
where event_date between current_date and current_date + interval 30 day and lat is not null
  and (${$showMajor} or is_indie)
```

```sql upcoming_teams
select event_id, team_key, team_name from gigs.event_teams
where event_date between current_date and current_date + interval 30 day
  and (${$showMajor} or is_indie)
```

```sql map_venues
select venue_name, lat, lon, count(*) as gigs_30d,
       '${base}/venue?v=' || url_encode(venue_key) as href
from gigs.events
where event_date between current_date and current_date + interval 30 day and lat is not null
  and (${$showMajor} or is_indie)
group by all

```

앞으로 30일 동안 가까운 공연을 거리순으로 보여 드려요. 위치는 이 기기 안에서만 계산하고 **서버로 보내지 않아요**.

<div class="gig-tools">
	<button type="button" class="gig-chip border-primary text-primary" on:click={useMyLocation} disabled={geoState === 'asking'}>
		{geoState === 'asking' ? '위치 확인 중…' : '📍 내 위치 쓰기'}
	</button>
	<span class="text-sm text-base-content-muted">또는</span>
	<label class="text-sm" for="area-pick">동네 고르기</label>
	<select id="area-pick" class="gig-select" value={areaName} on:change={(e) => pickArea(e.currentTarget.value)}>
		<option value="">시·군·구를 골라 주세요</option>
		{#each areaRows as a}
			<option value={a.area}>{a.area} (공연장 {a.venue_count})</option>
		{/each}
	</select>
	<MajorToggle />
</div>

{#if geoState === 'denied'}
	<p class="text-sm text-negative">위치를 허락하지 않으셨어요. 괜찮아요, 위에서 동네를 골라 주세요.</p>
{:else if geoState === 'unsupported'}
	<p class="text-sm text-negative">이 브라우저는 위치를 쓸 수 없어요. 동네를 골라 주세요.</p>
{/if}

{#if map_venues?.error}
	<p class="text-sm text-negative">지도 자료를 불러오지 못했어요: {map_venues.error.message}</p>
{/if}

{#key mapKey}
	<PointMap
		data={map_venues}
		lat="lat"
		long="lon"
		pointName="venue_name"
		startingLat={origin?.lat}
		startingLong={origin?.lon}
		startingZoom={origin ? NEAR_ZOOM : undefined}
		color="primary"
		opacity={0.8}
		basemap={"https://tile.openstreetmap.org/{z}/{x}/{y}.png"}
		attribution="© OpenStreetMap contributors"
		link="href"
		height={320}
		legend={false}
		tooltipType="hover"
		tooltip={[{ id: 'venue_name', showColumnName: false, valueClass: 'font-semibold' }, { id: 'gigs_30d', title: '30일 공연' }]}
	/>
{/key}

{#if origin}
	<h3 class="markdown">{origin.label}에서 가까운 공연</h3>
	{#if nearby.length > 0 && nearby[0].km > NEAR_KM}
		<p class="text-sm text-base-content-muted">{NEAR_KM}km 안에는 30일 동안 잡힌 공연이 없어서, 가장 가까운 곳({Math.round(nearby[0].km)}km)부터 보여 드려요.</p>
	{/if}
	<EventList events={nearby} teams={upcoming_teams} limit={40} empty="30일 안에 가까운 공연이 없어요." />
{:else}
	<p class="gig-empty text-base-content-muted">위치를 허락하거나 동네를 고르면 가까운 공연을 거리순으로 보여 드려요.</p>
{/if}
