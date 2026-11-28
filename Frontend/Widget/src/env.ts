import { defineEnvVars } from '@sveltejs/kit/env';

export const variables = defineEnvVars({
	FASTAPI_BASE_URL: {
		description: 'Base URL the Widget server uses to reach FastAPI',
		schema: (value) => {
			if (!value || !URL.canParse(value)) {
				throw new Error('FASTAPI_BASE_URL must be an absolute HTTP or HTTPS URL');
			}
			const url = new URL(value);
			if (!['http:', 'https:'].includes(url.protocol) || url.search || url.hash) {
				throw new Error(
					'FASTAPI_BASE_URL must be an HTTP or HTTPS base URL without a query or fragment'
				);
			}
			return url.href.endsWith('/') ? url.href : url.href + '/';
		}
	}
});
