<script>
	import '$lib/fonts_cdn.css'; // 글꼴은 CDN에서 (Evidence 기본 fonts.css 대신)
	import '../app.css';
	import '$lib/gigs.css';
	import { EvidenceDefaultLayout } from '@evidence-dev/core-components';
	export let data;
</script>

<EvidenceDefaultLayout
	{data}
	title="기글 공연 찾기"
	homePageName="이번 주"
	neverShowQueries={true}
	hideTOC={true}
	hideBreadcrumbs={true}
	builtWithEvidence={false}
	githubRepo="https://github.com/leegmyung/gigle-research"
>
	<slot slot="content" />
</EvidenceDefaultLayout>
