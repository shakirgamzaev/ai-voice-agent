<script lang="ts">
	import NavButton from '#lib/uiComponents/NavButton.svelte';
	import WidgetHeader from '#lib/uiComponents/WidgetHeader.svelte';
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();
</script>

<main>
	<WidgetHeader title={`Hi, ${data.customer.name}!`} subtitle="How can we help you today?" />
	<section class="grid grid-cols-[1fr] p-4">
		<NavButton url="/chats" organizationId={data.customer.organization_id}></NavButton>
	</section>
</main>
