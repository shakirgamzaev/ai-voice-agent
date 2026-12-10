<script lang="ts">
	import ConvListItem from './ConvListItem.svelte';
	import type { PageData } from '../$types';
	let { threads }: { threads: PageData['threads'] } = $props();
	
</script>

<div class="flex w-full flex-col overflow-hidden max-h-ful">
	{#each threads as thread (thread.thread_id)}
		<ConvListItem
			customerUserName={thread.customer_name}
			dateLastMessage={new Date(thread.latest_message_at ?? thread.created_at)}
			latestMessageText={thread.latest_message_text ?? 'No messages yet'}
			conversationStatus="unresolved"
		/>
	{/each}
</div>
