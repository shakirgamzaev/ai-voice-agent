import { FASTAPI_BASE_URL } from '$app/env/private';
import { resolve } from '$app/paths';
import { error, redirect, type RequestEvent, type Cookies } from '@sveltejs/kit';

export const sessionCookie = 'mira_customer_session';

export function forwardSessionCookie(cookies: Cookies, response: Response) {
	for (const header of response.headers.getSetCookie()) {
		const { name, value, ...options } = cookies.parse(header);
		if (name === sessionCookie && value) cookies.set(name, value, options);
	}
}

type Customer = {
	id: string;
	organization_id: string;
	name: string;
	email: string;
	thread_id: string;
};

export async function requireWidgetCustomer(event: RequestEvent): Promise<Customer> {
	event.setHeaders({ 'cache-control': 'private, no-store' });
	const query = new URLSearchParams({ organization_id: getOrganizationId(event.url) });
	if (!event.cookies.get(sessionCookie)) redirectToWidgetSignIn(event.url);
	const response = await fetchCustomerApi(event, `customer-session?${query}`);
	if (response.status === 401) redirectToWidgetSignIn(event.url);
	if (!response.ok) error(502, 'Could not load the customer session.');
	const customer = (await response.json()) as Customer | null;
	if (customer === null) redirectToWidgetSignIn(event.url);
	return customer;
}

export function redirectToWidgetSignIn(url: URL): never {
	const query = new URLSearchParams({ organization_id: getOrganizationId(url) });
	redirect(303, `${resolve('/sign-in')}?${query}`);
}

export function getOrganizationId(url: URL) {
	const id = url.searchParams.get('organization_id');
	if (!id) error(400, 'This widget needs an organization ID.');
	return id;
}

export async function fetchCustomerApi(
	event: RequestEvent,
	path: string,
	options: RequestInit = {}
) {
	const headers = new Headers(options.headers);
	const token = event.cookies.get(sessionCookie);
	if (token) headers.set('cookie', `${sessionCookie}=${encodeURIComponent(token)}`);
	try {
		return await event.fetch(new URL(path, FASTAPI_BASE_URL), {
			...options,
			headers,
			credentials: 'omit',
			redirect: 'error'
		});
	} catch {
		error(502, 'Could not reach the customer service. Please try again.');
	}
}
