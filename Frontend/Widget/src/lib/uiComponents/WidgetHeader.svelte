<script lang="ts">
	let { title, subtitle }: { title: string; subtitle?: string } = $props();
</script>

<header
	class="flex flex-col items-start gap-4 bg-linear-to-b from-[#508dff] to-[#2563eb] p-4 py-7 text-white"
>
	<h1 class="text-4xl">{title}</h1>
	{#if subtitle}<p>{subtitle}</p>{/if}
</header>
