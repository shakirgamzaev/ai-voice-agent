<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { onDestroy, onMount, tick } from 'svelte';
	import { SvelteSet } from 'svelte/reactivity';
	import ChatBubble from './ChatBubble.svelte';
	import TypeMessage from './TypeMessage.svelte';
	import type { PageData } from './$types';

	let { threadId, history }: PageData = $props();
	type Message = {
		id: string;
		text: string;
		replyTo?: string;
		lastEventId?: string;
		connection?: 'waiting' | 'reconnecting' | 'closed';
	};
	let messages = $state<Message[]>([]);
	// If the page reloads its data in place, show each saved turn only once.
	const savedKeys = $derived(
		new Set(
			history.map((m) =>
				m.role === 'assistant' && m.reply_to_message_id ? 'reply:' + m.reply_to_message_id : m.id
			)
		)
	);
	let draft = $state('');
	let sending = $state(false);
	let sendError = $state('');
	let list: HTMLDivElement;
	const streams = new SvelteSet<EventSource>();
	const lifetime = new AbortController();
	onMount(() => {
		void scrollToLatest();
	});
	onDestroy(() => {
		lifetime.abort();
		for (const stream of streams) stream.close();
	});

	async function scrollToLatest() {
		await tick();
		if (list) list.scrollTop = list.scrollHeight;
	}

	function listen(reply: Message) {
		if (!reply.replyTo) return;
		const path = `/api/messages/${encodeURIComponent(reply.replyTo)}/events`;
		const query = reply.lastEventId ? `?${new URLSearchParams({ after: reply.lastEventId })}` : '';
		const stream = new EventSource(path + query);
		streams.add(stream);
		reply.connection = 'waiting';
		stream.onopen = () => {
			reply.connection = 'waiting';
		};
		stream.addEventListener('delta', (event: MessageEvent<string>) => {
			const chunk = JSON.parse(event.data) as { text: string };
			const atBottom = list.scrollHeight - list.clientHeight - list.scrollTop < 48;
			reply.text += chunk.text;
			reply.lastEventId = event.lastEventId;
			if (atBottom) void scrollToLatest();
		});
		stream.addEventListener('done', () => {
			stream.close();
			streams.delete(stream);
			reply.connection = undefined;
		});
		stream.onerror = () => {
			if (stream.readyState === EventSource.CLOSED) {
				streams.delete(stream);
				reply.connection = 'closed';
			} else {
				reply.connection = 'reconnecting';
			}
		};
	}

	async function send() {
		const text = draft.trim();
		if (sending || !text) return;
		sending = true;
		sendError = '';
		const submittedDraft = draft;
		try {
			const messageId = crypto.randomUUID();
			const response = await fetch(`/api/threads/${encodeURIComponent(threadId)}/messages`, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ message_id: messageId, text }),
				signal: lifetime.signal
			});
			if (response.status === 401) {
				await invalidateAll();
				return;
			}
			if (response.status !== 202) throw new Error('Delivery unconfirmed');
			const accepted = (await response.json()) as { message_id: string };
			if (lifetime.signal.aborted) return;
			if (draft === submittedDraft) draft = '';
			messages.push(
				{ id: messageId, text },
				{ id: 'reply:' + accepted.message_id, replyTo: accepted.message_id, text: '' }
			);
			listen(messages[messages.length - 1]);
			void scrollToLatest();
		} catch {
			if (!lifetime.signal.aborted) sendError = 'Could not confirm that your message was sent.';
		} finally {
			sending = false;
		}
	}
</script>

<div
	bind:this={list}
	class="grid grid-cols-[1fr] content-start gap-y-8 overflow-y-auto bg-[#f6f6f6] p-6"
>
	{#each history as message (message.id)}
		<ChatBubble isAiGenerated={message.role === 'assistant'} text={message.text} />
	{/each}
	{#each messages.filter((message) => !savedKeys.has(message.id)) as message (message.id)}
		<ChatBubble
			isAiGenerated={!!message.replyTo}
			text={message.text || (message.connection === 'waiting' ? 'Waiting for reply…' : '')}
		/>
		{#if message.connection === 'reconnecting'}
			<p role="status">Reconnecting…</p>
		{:else if message.connection === 'closed'}
			<button
				type="button"
				class="justify-self-start text-blue-700 underline"
				onclick={() => listen(message)}
			>
				Reconnect to reply
			</button>
		{/if}
	{/each}
</div>
<div>
	{#if sendError}<p role="alert" class="px-4 py-2 text-red-700">{sendError}</p>{/if}
	<TypeMessage bind:draft {sending} onSend={send} />
</div>
