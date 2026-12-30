---
title: 이번 주
sidebar_position: 1
---

<script>
	import EventList from '$lib/EventList.svelte';
	import { dateRange, sqlString } from '$lib/gigs.js';
	import MajorToggle from '$lib/MajorToggle.svelte';
	import { showMajor, weekPeriod } from '$lib/stores.js';

	const MODES = [
		{ id: 'today', label: '오늘' },
		{ id: 'weekend', label: '주말' },
		{ id: 'week', label: '이번 주' }
	];

	$: range = dateRange(new Date(), $weekPeriod);
	$: gigs = Array.from(week_events ?? []).filter((e) => e.kind === '공연');
	$: parties = Array.from(week_events ?? []).filter((e) => e.kind === '파티');
</script>

```sql week_events
-- 오늘 / 주말(다가오는 토·일, 일요일이면 오늘만) / 이번 주(오늘부터 7일)
with r as (
    select case ${sqlString($weekPeriod)}
             when 'today' then current_date
             when 'weekend' then case when isodow(current_date) = 7 then current_date
                                      else current_date + cast(6 - isodow(current_date) as integer) end
             else current_date end as d_from,
           case ${sqlString($weekPeriod)}
             when 'today' then current_date
             when 'weekend' then case when isodow(current_date) = 7 then current_date
                                      else current_date + cast(7 - isodow(current_date) as integer) end
             else current_date + 6 end as d_to
)
select e.* from gigs.events e, r
where e.event_date between r.d_from and r.d_to
  and (${$showMajor} or e.is_indie)
order by e.event_date, e.venue_name
```

```sql week_teams
select t.event_id, t.team_key, t.team_name
from gigs.event_teams t
where t.event_id in (select event_id from ${week_events})
```

국내 인디·마이너 씬 공연과 파티를 모아 보여 드려요. 기본은 인디 공연장 공연만이고, 큰 공연장·공공 공연장 공연도 보려면 '대형·공공 공연도 보기'를 켜 주세요. 공연장이나 팀 이름을 누르면 자세히 볼 수 있어요. 처음이면 [이렇게 써요](/guide)를 봐 주세요.

<div class="gig-tools">
	<div role="group" aria-label="기간" class="flex gap-2">
		{#each MODES as m}
			<button type="button" class="gig-chip" class:border-primary={$weekPeriod === m.id} class:text-primary={$weekPeriod === m.id} aria-pressed={$weekPeriod === m.id} on:click={() => weekPeriod.set(m.id)}>{m.label}</button>
		{/each}
	</div>
	<span class="text-sm text-base-content-muted">{range.from === range.to ? range.from : `${range.from} ~ ${range.to}`}</span>
	<MajorToggle />
</div>

{#if week_events?.error}
	<p class="text-sm text-negative">공연을 불러오지 못했어요: {week_events.error.message}</p>
{/if}

<Tabs id="kind">
	<Tab label="공연">
		<p class="text-sm text-base-content-muted">{gigs.length}건</p>
		<EventList events={gigs} teams={week_teams} empty="이 기간에 잡힌 공연이 아직 없어요." />
	</Tab>
	<Tab label="파티">
		<EventList events={parties} teams={week_teams} empty="파티 정보는 모으는 중이에요 (모스·VISLA·RA 서울부터 붙일 예정이에요)." />
	</Tab>
</Tabs>
