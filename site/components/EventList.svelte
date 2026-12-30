<script>
	// 공연 목록 한 덩어리: 날짜 · 공연장(링크) · 출연 팀(링크). 거리(km)가 있으면 같이 보여요.
	import { base } from '$app/paths';
	import { formatDay, groupTeams } from './gigs.js';
	// 컴포넌트 안 링크는 Evidence가 basePath를 붙여 주지 않아서 직접 붙여요(.md 화면은 자동).
	/** 공연 줄들(events 표 모양) */
	export let events = [];
	/** 출연 팀 줄들(event_teams 표 모양) */
	export let teams = [];
	export let empty = '보여 줄 공연이 없어요.';
	export let limit = 50;
	/** 이 팀은 굵게(아티스트 화면) */
	export let highlight = '';
	/** 공연장 화면처럼 공연장이 하나뿐이면 false */
	export let showVenue = true;
	/** 공연마다 덧붙일 한 줄(예: '좋아하는 실리카겔과 비슷해요'). (공연) => 글자 */
	export let note = null;

	const metaOf = (e) => [[e.sido, e.district].filter(Boolean).join(' '), e.kind === '파티' ? '파티' : ''].filter(Boolean).join(' · ');

	$: byEvent = groupTeams(teams);
	$: rows = Array.from(events ?? []).slice(0, limit);
	$: total = Array.from(events ?? []).length;
</script>

{#if rows.length === 0}
	<p class="gig-empty text-base-content-muted">{empty}</p>
{:else}
	<ul class="gig-list">
		{#each rows as e (e.event_id)}
			<li class="gig-row">
				<div class="gig-when">
					<div class="font-semibold">{formatDay(e.event_date)}</div>
					{#if e.start_time}<div class="text-sm text-base-content-muted">{e.start_time}</div>{/if}
					{#if e.km != null}<div class="text-sm text-primary">{e.km < 10 ? e.km.toFixed(1) : Math.round(e.km)}km</div>{/if}
				</div>
				<div>
					{#if showVenue}
						<a data-sveltekit-reload class="font-semibold text-primary" href="{base}/venue?v={encodeURIComponent(e.venue_key)}">{e.venue_name}</a>
						<span class="text-sm text-base-content-muted">{metaOf(e)}</span>
					{:else if e.kind === '파티'}
						<span class="text-sm text-base-content-muted">파티</span>
					{/if}
					{#if note && note(e)}<div class="text-sm text-primary">{note(e)}</div>{/if}
					{#if e.title}<div class="text-sm">{e.title}</div>{/if}
					<div class="gig-teams text-sm">
						{#each byEvent.get(e.event_id) ?? [] as t (t.team_key)}
							{#if t.team_key.startsWith('@')}
								<span class="text-base-content-muted" title="아직 팀과 이어지지 않은 인스타 계정">{t.team_name}</span>
							{:else}
								<a data-sveltekit-reload href="{base}/artist?team={encodeURIComponent(t.team_key)}" class:font-bold={t.team_key === highlight}>{t.team_name}</a>
							{/if}
						{/each}
					</div>
					{#if e.ticket_url}<a class="text-sm text-primary" href={e.ticket_url} target="_blank" rel="noopener">예매 ↗</a>{/if}
				</div>
			</li>
		{/each}
	</ul>
	{#if total > rows.length}
		<p class="text-sm text-base-content-muted">앞의 {rows.length}건만 보여요 (전체 {total}건).</p>
	{/if}
{/if}
