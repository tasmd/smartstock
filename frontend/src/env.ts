import { defineEnvVars } from '@sveltejs/kit/env';
export const variables = defineEnvVars({
	SMARTSTOCK_PREVIEW: { schema: (value) => value ?? '0' },
	SMARTSTOCK_API_ORIGIN: { schema: (value) => value ?? 'http://127.0.0.1:9000' }
});
