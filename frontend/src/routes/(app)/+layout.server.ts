import type { Session } from '#lib/api/types.js';
import { read } from '#lib/server/load.js';
export const load = async ({ fetch }) => {
	const result = await read<Session>(fetch, '/me');
	return { session: result.value, sessionError: result.problem };
};
