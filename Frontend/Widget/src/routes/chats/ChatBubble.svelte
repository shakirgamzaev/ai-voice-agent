<script lang="ts">
	let props: { isAiGenerated: boolean; text: string } = $props();
</script>

<div
	class={[
		'max-w-[20rem] self-start rounded-lg bg-linear-to-b p-3 wrap-anywhere whitespace-pre-wrap shadow-[0_0_3px_2px_rgba(0,0,0,0.1)]',
		props.isAiGenerated
			? 'justify-self-start from-white to-[#f7f7f7] text-gray-900'
			: 'justify-self-end from-[#508dff] to-[#2563eb] text-white'
	]}
>
	{props.text}
</div>
