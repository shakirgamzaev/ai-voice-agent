import { FASTAPI_URL } from '$app/env/private';
import { auth } from '#lib/auth.js';
import { error } from '@sveltejs/kit';
import type { LayoutServerLoad } from './$types';

type DashboardThread = {
	thread_id: string;
	thread_status: 'unresolved' | 'resolved' | 'escalated';
	customer_user_id: string;
	customer_name: string;
	created_at: string;
	latest_message_text: string | null;
	latest_message_at: string | null;
};

export const load: LayoutServerLoad = async ({ request, parent, fetch, setHeaders }) => {
	const { organization } = await parent();
	const { token } = await auth.api.getToken({ headers: request.headers });// get the jwt token from better auth so that a backend can make a request to fatsapi backend
	const url = new URL('/dashboard/threads', FASTAPI_URL);
	url.searchParams.set('organization_id', organization.id);

	setHeaders({ 'cache-control': 'private, no-store' });
	const response = await fetch(url, {
		credentials: 'omit',
		headers: { Authorization: `Bearer ${token}` }
	}).catch(() => error(502, 'Could not reach the conversations service.'));

	if (response.status === 401) error(401, 'The conversations service could not verify your session.');
	if (response.status === 403) error(403, 'You do not have access to this organization’s conversations.');
	if (!response.ok) error(502, 'Could not load conversations.');

	const threads: DashboardThread[] = await response.json();
	return { threads };
};
