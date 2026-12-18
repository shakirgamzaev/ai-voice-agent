<script lang="ts">
	import ConversationList from './ConversationList/ConversationList.svelte';
	import ConversationThread from './ConversationThread/ConversationThread.svelte';
	import { handleSocketMessage, type DashboardThread, type IncomingMessage } from './handleSocketMessage';
	import { navigating } from '$app/state';
	import type { PageProps } from './$types';
	import { onMount } from 'svelte';
	import { requestJwtToken } from '#lib/utils/requestJwtToken.ts';
	import { FASTAPI_WEBSOCKET_URL } from '$app/env/public';

	let { data }: PageProps = $props();
	let pendingThreadId = $derived(navigating.to?.url.searchParams.get('thread_id'));
	let selectedThreadId = $derived(pendingThreadId ?? data.threadId);

	let incomingThreads = $state<DashboardThread[]>([]);
	let incomingMessages = $state<Record<string, IncomingMessage[]>>({});
	let incomingStatuses = $state<Record<string, DashboardThread['thread_status']>>({});

	let allThreads = $derived.by(() => {
		//extract the ids of threads received from initial http load, NOT the websocket
		const savedIds = new Set(data.threads.map((thread) => thread.thread_id)); 

		// iterate of threads received via a websocket, removing the potential duplicate threads that could alreayd be in memeory from http intial request for threads
		const newThreads = incomingThreads.filter((thread) => !savedIds.has(thread.thread_id));

		//combine both, http and websocket threads, deduplicated into a single array
		const threads = [...newThreads, ...data.threads].map((thread) => {
			const status = incomingStatuses[thread.thread_id];
			if (status && thread.thread_status !== 'resolved') {
				thread = { ...thread, thread_status: status };
			}

			let latestAt = thread.latest_message_at ? Date.parse(thread.latest_message_at) : -Infinity;
			let latest: IncomingMessage | undefined;
			
			for (const message of incomingMessages[thread.thread_id] ?? []) {
				const timestamp = Date.parse(message.created_at);
				if (timestamp > latestAt) {
					latestAt = timestamp;
					latest = message;
				}
			}

			if (!latest) return thread;
			return { ...thread, latest_message_text: latest.text, latest_message_at: latest.created_at };
		});

		const activity = (thread: DashboardThread) => Date.parse(thread.latest_message_at ?? thread.created_at);
		return threads.sort((a, b) => activity(b) - activity(a));
	});

	let activeThread = $derived(allThreads.find((thread) => thread.thread_id === data.threadId));

	function applyStatus(threadId: string, status: DashboardThread['thread_status']) {
		if (incomingStatuses[threadId] !== 'resolved') incomingStatuses[threadId] = status;
	}

	let allMessages = $derived.by(() => {
		if (!data.threadId) return [];

		const incoming = incomingMessages[data.threadId] ?? [];
		const savedIds = new Set(data.messages.map((message) => message.id));

		return [
			...data.messages,
			...incoming.filter((message) => !savedIds.has(message.id))
		];
	});

	let websocket: WebSocket | undefined;
	let disposed = false;

	async function connectWebSocket() {
		const token = await requestJwtToken();
		if (disposed) {
			return;
		}

		let url = new URL(FASTAPI_WEBSOCKET_URL);
		url.searchParams.set('organization_id', data.organization.id);
		const socket = new WebSocket(url);
		websocket = socket;

		socket.onopen = () => {
			socket.send(JSON.stringify({ token }));
		};

		socket.onmessage = (event: MessageEvent<string>) => {
			handleSocketMessage(event, { allThreads, incomingThreads, incomingMessages, incomingStatuses });
		};
	}

	onMount(() => {
		void connectWebSocket().catch(console.error);

		return () => {
			disposed = true;
			websocket?.close();
		};
	});
</script>

<main class="grid h-full max-h-dvh grid-cols-[minmax(18rem,23.4rem)_2px_1fr]">
	<div class="max-h-dvh w-full overflow-scroll">
		<ConversationList threads={allThreads} {selectedThreadId} />
	</div>

	<div class="bg-[#d5d5d5]"></div>
	<div class="min-h-0 min-w-0">
		<ConversationThread
			thread={activeThread}
			messages={allMessages}
			onStatusChange={applyStatus}
		/>
	</div>
</main>
