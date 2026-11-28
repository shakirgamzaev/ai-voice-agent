<script lang="ts">
	import WidgetHeader from '#lib/uiComponents/WidgetHeader.svelte';
	import type { PageProps } from './$types';

	let { form }: PageProps = $props();
</script>

<svelte:head><title>Sign in</title></svelte:head>

<main>
	<WidgetHeader title="Sign in" subtitle="Enter your details to start chatting." />
	<form method="POST" class="grid gap-5 p-4">
		<label class="grid gap-2">
			Name
			<input
				name="name"
				type="text"
				autocomplete="name"
				required
				value={form?.name ?? ''}
				class="rounded-lg border border-gray-300 px-3 py-2 focus:outline-blue-600"
			/>
		</label>
		<label class="grid gap-2">
			Email
			<input
				name="email"
				type="email"
				autocomplete="email"
				required
				maxlength="254"
				value={form?.email ?? ''}
				class="rounded-lg border border-gray-300 px-3 py-2 focus:outline-blue-600"
			/>
		</label>
		{#if form?.message}<p role="alert" class="text-sm text-red-700">{form.message}</p>{/if}
		<button
			type="submit"
			class="cursor-pointer rounded-lg bg-blue-700 px-4 py-2 font-medium text-white active:bg-blue-800"
		>
			Continue
		</button>
	</form>
</main>
