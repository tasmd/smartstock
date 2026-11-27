import { dev } from '$app/env';
import { SMARTSTOCK_API_ORIGIN } from '$app/env/private';
import { previewMode } from '#lib/server/mode.js';
import { forward } from '#lib/server/proxy.js';
import type { RequestHandler } from './$types';
const handle: RequestHandler = async ({ request }) => {
	if (dev && previewMode) {
		const { handlePreview } = await import('#lib/server/preview/handler.js');
		return handlePreview(request);
	}
	return forward(request, SMARTSTOCK_API_ORIGIN);
};
export const GET = handle;
export const POST = handle;
export const PATCH = handle;
