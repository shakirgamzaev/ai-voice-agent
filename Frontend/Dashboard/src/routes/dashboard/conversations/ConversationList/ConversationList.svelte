<script lang="ts">
	import ConvListItem from './ConvListItem.svelte';

	const conversationList = Array.from({ length: 30 }, (_, index) => index);
	const statuses = ['resolved', 'unresolved', 'escalated'] as const;
	const previewTime = Date.now();
</script>

<div class="flex w-full flex-col overflow-hidden max-h-ful">
	{#each conversationList as index (index)}
		<ConvListItem
			customerUserName={`Customer ${index}`}
			dateLastMessage={new Date(previewTime - index * 60_000)}
			latestMessageText="Could you help me check whether my order is eligible for a refund? I was checking it out"
			conversationStatus={statuses[index % statuses.length]}
		/>
	{/each}
</div>
