<script lang="ts">
	import ConversationList from './ConversationList/ConversationList.svelte';
	import ConversationThread from './ConversationThread/ConversationThread.svelte';
	import { navigating } from '$app/state';
	import type { PageProps } from './$types';
	import { onMount } from "svelte"
	import { requestJwtToken } from '#lib/utils/requestJwtToken.ts';
	import {FASTAPI_WEBSOCKET_URL} from "$app/env/public"


	let { data }: PageProps = $props();
	let pendingThreadId = $derived(navigating.to?.url.searchParams.get('thread_id'));
	let selectedThreadId = $derived(pendingThreadId ?? data.threadId);

	type DashboardThread = PageProps["data"]["threads"][number]
	let incomingThreads = $state<DashboardThread[]>([])
	let allThreads = $derived(
		[...incomingThreads, ...data.threads]
	)
	type ThreadCreatedEvent = {
		type: "thread.created";
		thread: DashboardThread
	}

	let websocket: WebSocket | undefined
	let disposed = false;

	async function connectWebSocket() {
		const token = await requestJwtToken()
		if (disposed) {
			return
		}

		let url = new URL(FASTAPI_WEBSOCKET_URL)
		url.searchParams.set("organization_id", data.organization.id)
		const socket = new WebSocket(url)
		websocket = socket

		socket.onopen = () => {
			socket.send(JSON.stringify({token}))
		}

		socket.onmessage = (event: MessageEvent<string>) => {
			if (event.data === "Authentication passed") return;

			const payload = JSON.parse(event.data) as ThreadCreatedEvent

			if (payload.type === "thread.created" &&
				!allThreads.some(thread => thread.thread_id === payload.thread.thread_id)) {
				incomingThreads.unshift(payload.thread);
			}
		}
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
	<div>
		<ConversationThread messages={data.messages}></ConversationThread>
	</div>
</main>
