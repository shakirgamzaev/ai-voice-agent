<script lang="ts">
	import ConversationList from './ConversationList/ConversationList.svelte';
	import ConversationThread from './ConversationThread/ConversationThread.svelte';
	import { navigating } from '$app/state';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	let pendingThreadId = $derived(navigating.to?.url.searchParams.get('thread_id'));
	let selectedThreadId = $derived(pendingThreadId ?? data.threadId);
</script>

<main class="grid h-full max-h-dvh grid-cols-[minmax(18rem,23.4rem)_2px_1fr]">
	<div class="max-h-dvh w-full overflow-scroll">
		<ConversationList threads={data.threads} {selectedThreadId} />
	</div>

	<div class="bg-[#d5d5d5]"></div>
	<div>
		<ConversationThread messages={data.messages}></ConversationThread>
	</div>
</main>
