import { error } from '@sveltejs/kit';
import type { Page, Resource, Location, Settings } from '#lib/api/types.js';
import { read } from '#lib/server/load.js';
const endpoints: Record<string, string> = {
	inventory: '/bins',
	products: '/products',
	locations: '/locations',
	bins: '/bins',
	devices: '/devices',
	movements: '/movements',
	alerts: '/alerts',
	history: '/measurements',
	settings: '/settings'
};
export const load = async ({ params, url, fetch, parent }) => {
	const endpoint = endpoints[params.section];
	if (!endpoint) error(404, 'Page not found');
	const { session } = await parent();
	const query = new URLSearchParams();
	for (const key of [
		'search',
		'page',
		'status',
		'state',
		'location_id',
		'bin_id',
		'product_id',
		'device_id',
		'from',
		'to'
	]) {
		const value = url.searchParams.get(key);
		if (value) query.set(key, value);
	}
	query.set('page_size', '10');
	const path = endpoint + (params.section === 'settings' ? '' : '?' + query);
	const result = session
		? await read<Page<Resource> | Settings>(fetch, path)
		: { value: null, problem: 'Connect the stock service to load this view.' };
	const locations =
		params.section === 'bins' && session
			? ((await read<Page<Location>>(fetch, '/locations?page_size=100')).value?.items ?? [])
			: [];
	return {
		section: params.section,
		endpoint: path,
		content: result.value,
		problem: result.problem,
		locations
	};
};
