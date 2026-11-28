import { fetchCustomerApi } from '#lib/server/customer-session.js';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async (event) => {
	const after = event.url.searchParams.get('after');
	const query = after ? `?${new URLSearchParams({ after })}` : '';
	const lastId = event.request.headers.get('last-event-id');
	const response = await fetchCustomerApi(
		event,
		`messages/${encodeURIComponent(event.params.messageId)}/events${query}`,
		{
			headers: lastId ? { 'last-event-id': lastId } : {},
			signal: event.request.signal
		}
	);
	return new Response(response.body, {
		status: response.status,
		headers: {
			'content-type': response.headers.get('content-type') ?? 'application/octet-stream',
			'cache-control': 'no-store',
			'x-accel-buffering': 'no'
		}
	});
};
