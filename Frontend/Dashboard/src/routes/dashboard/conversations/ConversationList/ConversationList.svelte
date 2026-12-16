<script lang="ts">
	import { navigating, page } from '$app/state';
	import ConvListItem from './ConvListItem.svelte';
	import type { PageData } from '../$types';

	let { threads, selectedThreadId }: {
		threads: PageData['threads'];
		selectedThreadId?: string | null;
	} = $props();

	let activeThreadId = $derived(
		selectedThreadId ?? (navigating.to?.url ?? page.url).searchParams.get('thread_id')
	);
</script>

<div class="flex w-full flex-col">
	{#each threads as thread (thread.thread_id)}
		<ConvListItem
			threadId={thread.thread_id}
			customerUserName={thread.customer_name}
			dateLastMessage={new Date(thread.latest_message_at ?? thread.created_at)}
			latestMessageText={thread.latest_message_text ?? 'No messages yet'}
			conversationStatus={thread.thread_status}
			isSelected={thread.thread_id === activeThreadId}
		/>
	{/each}
</div>
