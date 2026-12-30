<script>
	// '대형·공공 공연도 보기' 칸 하나. 이번 주·내 근처·공연장 화면이 같은 값을 써요(이 브라우저에 기억).
	import { onMount } from 'svelte';
	import { showMajor } from './stores.js';

	const KEY = 'gigle.showMajor';
	onMount(() => {
		try {
			if (localStorage.getItem(KEY) === '1') showMajor.set(true);
		} catch {
			// 저장소를 못 쓰는 브라우저면 기본값(인디만)으로 둬요
		}
	});

	function toggle(e) {
		const on = e.currentTarget.checked;
		showMajor.set(on);
		try {
			localStorage.setItem(KEY, on ? '1' : '0');
		} catch {
			// 기억은 못 해도 지금 화면에는 반영돼요
		}
	}
</script>

<label class="gig-major text-sm">
	<input type="checkbox" checked={$showMajor} on:change={toggle} />
	대형·공공 공연도 보기
</label>
