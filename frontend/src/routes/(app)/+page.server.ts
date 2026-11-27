import type { Overview } from '#lib/api/types.js';
import { read } from '#lib/server/load.js';
export const load = async ({ fetch, parent }) => {
	const { session } = await parent();
	if (!session)
		return { overview: null, problem: 'Connect the stock service to load your workspace.' };
	const result = await read<Overview>(fetch, '/dashboard/overview');
	return { overview: result.value, problem: result.problem };
};
