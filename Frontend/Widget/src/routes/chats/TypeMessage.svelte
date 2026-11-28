<script lang="ts">
	import { Send } from '@lucide/svelte';
	let {
		draft = $bindable(),
		sending,
		onSend
	}: { draft: string; sending: boolean; onSend: () => Promise<void> } = $props();
</script>

<div>
	<div class="h-[2px] bg-[#dbdbdb]"></div>
	<form
		class="flex min-h-[10rem] items-start gap-8 p-4"
		onsubmit={(event) => {
			event.preventDefault();
			void onSend();
		}}
	>
		<input
			type="text"
			bind:value={draft}
			maxlength="2000"
			required
			aria-label="Message"
			class="min-w-0 grow p-2"
			placeholder="Type your message..."
		/>
		<button
			type="submit"
			aria-label="Send message"
			disabled={sending || !draft.trim()}
			class="cursor-pointer rounded-xl bg-blue-700 p-2.5 disabled:cursor-default disabled:opacity-50"
		>
			<Send color="white" size={20} />
		</button>
	</form>
</div>
