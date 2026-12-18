<script lang="ts">
	import type { PageData } from '../$types';
	import { ChatBubble } from '@voice-agent/ui';
	import type { DashboardThread } from '../handleSocketMessage';
	import EscalationButton from './EscalationButton.svelte';

	let {
		thread,
		messages,
		onStatusChange
	}: {
		thread: DashboardThread | undefined;
		messages: PageData['messages'];
		onStatusChange: (threadId: string, status: DashboardThread['thread_status']) => void;
	} = $props();
</script>

<main class="flex h-dvh flex-col overflow-y-scroll">
	{#if thread}
		<div class="flex items-center justify-between gap-3 border-b border-gray-200 p-4">
			<h2 class="truncate font-semibold">{thread.customer_name}</h2>
			{#key thread.thread_id}
				<EscalationButton {thread} {onStatusChange} />
			{/key}
		</div>
	{/if}
	<div class="grid min-h-0 flex-1 grid-cols-1 content-start gap-6 overflow-y-auto p-4">
		{#each messages as message (message.id)}
			<ChatBubble isAiGenerated={message.role === 'user'} text={message.text}></ChatBubble>
		{/each}
	</div>
</main>
