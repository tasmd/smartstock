import { redirect } from '@sveltejs/kit';
import { ApiError, request } from '#lib/api/client.js';
export async function read<T>(fetcher: typeof fetch, path: string) {
	try {
		return { value: await request<T>(path, { fetcher }), problem: null };
	} catch (error) {
		if (error instanceof ApiError && error.status === 401) redirect(303, '/login');
		return {
			value: null,
			problem: error instanceof Error ? error.message : 'The service is unavailable.'
		};
	}
}
