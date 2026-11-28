import { error } from '@sveltejs/kit';
import { fetchCustomerApi, forwardSessionCookie } from '#lib/server/customer-session.js';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async (event) => {
	if (event.request.headers.get('content-type')?.split(';')[0] !== 'application/json') {
		error(415, 'Expected a JSON message.');
	}
	const response = await fetchCustomerApi(
		event,
		`threads/${encodeURIComponent(event.params.threadId)}/messages`,
		{
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: await event.request.text(),
			signal: event.request.signal
		}
	);
	forwardSessionCookie(event.cookies, response);
	return new Response(response.body, {
		status: response.status,
		headers: {
			'content-type': response.headers.get('content-type') ?? 'application/json',
			'cache-control': 'no-store'
		}
	});
};
