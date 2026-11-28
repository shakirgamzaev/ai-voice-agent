import { resolve } from '$app/paths';
import { fail, redirect } from '@sveltejs/kit';
import {
	fetchCustomerApi,
	forwardSessionCookie,
	getOrganizationId,
	sessionCookie
} from '#lib/server/customer-session.js';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = ({ url }) => {
	getOrganizationId(url);
};

export const actions = {
	default: async (event) => {
		const organization_id = getOrganizationId(event.url);
		const data = await event.request.formData();
		const name = data.get('name');
		const email = data.get('email');
		const values = {
			name: typeof name === 'string' ? name.trim() : '',
			email: typeof email === 'string' ? email.trim() : ''
		};
		if (!values.name || !values.email) {
			return fail(422, { ...values, message: 'Enter your name and email address.' });
		}

		const response = await fetchCustomerApi(event, 'customer_users/', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ organization_id, ...values })
		});
		if (response.status === 401) {
			return fail(401, {
				...values,
				message: 'Email verification is required to access this account.'
			});
		}
		if (response.status === 404) {
			return fail(404, { ...values, message: 'This organization could not be found.' });
		}
		if (response.status === 422) {
			return fail(422, { ...values, message: 'Check your name and email address.' });
		}
		if (!response.ok) {
			return fail(502, { ...values, message: 'Could not sign in. Please try again.' });
		}

		forwardSessionCookie(event.cookies, response);
		if (!event.cookies.get(sessionCookie)) {
			return fail(502, { ...values, message: 'Could not start a session. Please try again.' });
		}
		redirect(303, `${resolve('/')}?${new URLSearchParams({ organization_id })}`);
	}
} satisfies Actions;
