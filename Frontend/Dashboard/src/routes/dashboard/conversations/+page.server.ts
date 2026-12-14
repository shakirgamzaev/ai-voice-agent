import { FASTAPI_URL } from '$app/env/private';
import { auth } from '#lib/auth.js';
import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

type HistoryMessage = {
	id: string;
	role: 'user' | 'assistant';
	text: string;
	reply_to_message_id: string | null;
};

export const load: PageServerLoad = async ({ url, request, fetch }) => {
	const threadId = url.searchParams.get('thread_id');
	if (!threadId) return { threadId: null, messages: [] };
    
	const { token } = await auth.api.getToken({ headers: request.headers });
	const endpoint = new URL(`/dashboard/threads/${encodeURIComponent(threadId)}/messages`, FASTAPI_URL);
	endpoint.searchParams.set('limit', '50');
	endpoint.searchParams.set('offset', '0');

	const response = await fetch(endpoint, {
		credentials: 'omit',
		headers: { Authorization: `Bearer ${token}` }
	}).catch(() => error(502, 'Could not reach the conversations service.'));

	if (response.status === 401) error(401, 'The conversations service could not verify your session.');
	if (response.status === 404) error(404, 'Conversation not found.');
	if (response.status === 422) error(400, 'Invalid thread ID.');
	if (!response.ok) error(502, 'Could not load conversation history.');

	const messages: HistoryMessage[] = await response.json();
	return { threadId, messages };
};
