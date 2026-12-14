<script lang="ts">
	import ConversationList from "./ConversationList/ConversationList.svelte";
	import ConversationThread from "./ConversationThread/ConversationThread.svelte";
	import {page, navigating} from "$app/state"
	import type { PageProps } from './$types';

	let { data }: PageProps = $props()
	let currentThreadId = $derived(page.url.searchParams.get("thread_id"))
	let pendingThreadId = $derived(navigating.to?.url.searchParams.get("thread_id"))
	let selectedThreadId = $derived(pendingThreadId ?? currentThreadId)
</script>

<main class="grid grid-cols-[minmax(18rem,23.4rem)_2px_1fr] h-full max-h-dvh ">
	<div class="max-h-dvh overflow-scroll w-full">
		<ConversationList threads={data.threads} />
	</div>
	<div class="bg-[#d5d5d5]"></div>
	<div class="p-2">
		<ConversationThread></ConversationThread>
	</div>
</main>
