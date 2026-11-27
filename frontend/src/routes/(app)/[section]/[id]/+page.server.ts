import { error } from '@sveltejs/kit';
import type { Bin, Device, Product, Measurement, Page } from '#lib/api/types.js';
import { read } from '#lib/server/load.js';
export const load = async ({ params, fetch, parent }) => {
	if (!['bins', 'products', 'devices'].includes(params.section)) error(404, 'Detail not found');
	const { session } = await parent();
	const path = `/${params.section}/${encodeURIComponent(params.id)}`;
	const result = session
		? await read<Bin | Product | Device>(fetch, path)
		: { value: null, problem: 'Connect the stock service to load this item.' };
	let history: Measurement[] = [],
		products: Product[] = [],
		devices: Device[] = [];
	if (params.section === 'bins' && result.value) {
		const loaded = await Promise.all([
			read<Page<Measurement>>(
				fetch,
				`/measurements?bin_id=${encodeURIComponent(params.id)}&page_size=48`
			),
			read<Page<Product>>(fetch, '/products?page_size=100'),
			read<Page<Device>>(fetch, '/devices?page_size=100')
		]);
		history = loaded[0].value?.items ?? [];
		products = loaded[1].value?.items ?? [];
		devices = loaded[2].value?.items ?? [];
	}
	return {
		section: params.section,
		endpoint: path,
		item: result.value,
		problem: result.problem,
		history,
		products,
		devices
	};
};
