import { error } from '@sveltejs/kit';
import {
	fetchCustomerApi,
	redirectToWidgetSignIn,
	requireWidgetCustomer
} from '#lib/server/customer-session.js';
import type { PageServerLoad } from './$types';

type HistoryMessage = {
	id: string;
	role: 'user' | 'assistant';
	text: string;
	reply_to_message_id: string | null;
};

export const load: PageServerLoad = async (event) => {
	const customer = await requireWidgetCustomer(event);
	const threadId = customer.thread_id;
	const response = await fetchCustomerApi(
		event,
		`threads/${encodeURIComponent(threadId)}/messages`
	);
	if (response.status === 401) redirectToWidgetSignIn(event.url);
	if (response.status === 404) error(404, 'Chat thread not found.');
	if (!response.ok) error(502, 'Could not load your chat history.');
	const history = (await response.json()) as HistoryMessage[];
	return { threadId, history };
};
