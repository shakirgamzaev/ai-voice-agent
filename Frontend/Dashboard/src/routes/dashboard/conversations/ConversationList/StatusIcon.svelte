<script lang="ts">
	import { Check, MoveRight, ArrowUp } from '@lucide/svelte';

	let {
		conversationStatus,
		iconSize
	}: { conversationStatus: 'resolved' | 'unresolved' | 'escalated'; iconSize: number } = $props();
	let color = '#ffffff';
	const backgrounds = {
		resolved: 'bg-status-resolved',
		unresolved: 'bg-status-unresolved',
		escalated: 'bg-status-escalated'
	};
</script>

<div class={['rounded-full p-1', backgrounds[conversationStatus]]}>
	{#if conversationStatus === 'resolved'}
		<Check {color} size={iconSize} />
	{:else if conversationStatus === 'unresolved'}
		<MoveRight {color} size={iconSize} />
	{:else}
		<ArrowUp {color} size={iconSize} />
	{/if}
</div>
