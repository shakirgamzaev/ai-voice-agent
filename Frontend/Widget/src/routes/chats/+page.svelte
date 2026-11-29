<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { ChevronLeft } from '@lucide/svelte';
	import Conversation from './Conversation.svelte';
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();
</script>

<main class="grid h-dvh grid-cols-[1fr] grid-rows-[auto_minmax(0,1fr)_auto]">
	<header
		class="flex items-center justify-start gap-5 bg-linear-to-b from-[#508dff] to-[#2563eb] p-5 text-white"
	>
		<a href={resolve('/') + page.url.search} aria-label="Back to welcome page">
			<ChevronLeft size={20} />
		</a>
		<h1 class="text-xl">Chat</h1>
	</header>
	{#key data.threadId}
		<Conversation threadId={data.threadId} history={data.history} />
	{/key}
</main>
