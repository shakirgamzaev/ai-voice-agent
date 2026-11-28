import { requireWidgetCustomer } from '#lib/server/customer-session.js';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	const customer = await requireWidgetCustomer(event);
	return { threadId: customer.thread_id };
};
