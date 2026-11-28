import { requireWidgetCustomer } from '#lib/server/customer-session.js';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => ({
	customer: await requireWidgetCustomer(event)
});
