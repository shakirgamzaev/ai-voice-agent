import type { PageData } from './$types';

export type DashboardThread = PageData['threads'][number];
export type HistoryMessage = PageData['messages'][number];
export type IncomingMessage = HistoryMessage & {
	created_at: string;
};

type ThreadCreatedEvent = {
	type: 'thread.created';
	thread: DashboardThread;
};

type MessageCreatedEvent = {
	type: 'message.created';
	thread_id: string;
	created_at: string;
	message: HistoryMessage;
};

type DashboardEvent = ThreadCreatedEvent | MessageCreatedEvent;

type ConversationState = {
	allThreads: DashboardThread[];
	incomingThreads: DashboardThread[];
	incomingMessages: Record<string, IncomingMessage[]>;
};

export function handleSocketMessage(
	event: MessageEvent<string>,
	{ allThreads, incomingThreads, incomingMessages }: ConversationState
) {
	if (event.data === 'Authentication passed') return;

	const payload = JSON.parse(event.data) as DashboardEvent;

	if (
		payload.type === 'thread.created' &&
		!allThreads.some((thread) => thread.thread_id === payload.thread.thread_id)
	) {
		incomingThreads.unshift(payload.thread);
	} else if (payload.type === 'message.created') {
		const { thread_id, message } = payload;
		incomingMessages[thread_id] ??= [];

		if (!incomingMessages[thread_id].some((m) => m.id === message.id)) {
			incomingMessages[thread_id].push({ ...message, created_at: payload.created_at });
		}
	}
}
