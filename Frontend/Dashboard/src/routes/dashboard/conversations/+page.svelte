<script lang="ts">
	import ConversationList from "./ConversationList/ConversationList.svelte";
	import type { PageProps } from './$types';
	let { data }: PageProps = $props()
</script>

<main class="grid grid-cols-[minmax(18rem,23.4rem)_2px_1fr] h-full max-h-dvh ">
	<div class="max-h-dvh overflow-scroll w-full">
		<ConversationList threads={data.threads} />
	</div>
	<div class="bg-[#d5d5d5]"></div>
	<div class="p-2">
		<p>messages</p>
	</div>
</main>
