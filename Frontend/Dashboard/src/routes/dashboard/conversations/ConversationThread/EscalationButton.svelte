<script lang="ts">
	import { FASTAPI_WEBSOCKET_URL } from '$app/env/public';
	import { requestJwtToken } from '#lib/utils/requestJwtToken.ts';
	import type { DashboardThread } from '../handleSocketMessage';
	import StatusIcon from '../ConversationList/StatusIcon.svelte';

	let {
		thread,
		onStatusChange
	}: {
		thread: DashboardThread;
		onStatusChange: (threadId: string, status: DashboardThread['thread_status']) => void;
	} = $props();

	let pending = $state(false);
	let error = $state('');
	let status = $derived(thread.thread_status);

	async function changeStatus() {
		if (pending || status === 'resolved') return;
		const threadId = thread.thread_id;
		const action = status === 'unresolved' ? 'escalate' : 'resolve';
		pending = true;
		error = '';
		try {
			// The HTTP routes and /dashboard/ws share the same FastAPI base path.
			const base = FASTAPI_WEBSOCKET_URL.replace(/^ws:/, 'http:').replace(/^wss:/, 'https:');
			const url = new URL(`./threads/${encodeURIComponent(threadId)}/${action}`, base);
			const token = await requestJwtToken();
			const response = await fetch(url, {
				method: 'POST',
				credentials: 'omit',
				headers: { Authorization: `Bearer ${token}` }
			});
			if (!response.ok) throw new Error('Status update failed');
			const { thread_status } = await response.json();
			if (thread_status !== 'escalated' && thread_status !== 'resolved') {
				throw new Error('Unexpected thread status');
			}
			onStatusChange(threadId, thread_status);
		} catch {
			error = 'Could not update the status. Please try again.';
		} finally {
			pending = false;
		}
	}
</script>

<div class="flex flex-col items-end gap-1">
	<button
		type="button"
		class="flex items-center gap-1.5 rounded-lg py-2 pr-4 pl-2.5 text-sm font-semibold text-white enabled:cursor-pointer enabled:active:brightness-90"
		class:bg-status-unresolved={status === 'unresolved'}
		class:bg-status-escalated={status === 'escalated'}
		class:bg-status-resolved={status === 'resolved'}
		disabled={pending || status === 'resolved'}
		aria-busy={pending}
		onclick={changeStatus}
	>
		<StatusIcon conversationStatus={status} iconSize={18} />
		<span class="capitalize">{status}</span>
	</button>
	{#if error}<p role="alert" class="text-sm text-red-700">{error}</p>{/if}
</div>
