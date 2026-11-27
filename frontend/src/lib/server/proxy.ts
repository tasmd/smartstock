/** Transport only: no credentials, fixtures or inventory business rules. */
export async function forward(
	request: Request,
	apiOrigin: string,
	fetcher: typeof fetch = fetch
): Promise<Response> {
	const problem = (status: number, code: string, message: string) =>
		Response.json(
			{ error: { code, message, field_errors: {}, request_id: crypto.randomUUID() } },
			{ status, headers: { 'Cache-Control': 'no-store' } }
		);
	const url = new URL(request.url);
	if (!['GET', 'HEAD'].includes(request.method) && request.headers.get('Origin') !== url.origin)
		return problem(403, 'invalid_origin', 'The request origin could not be verified.');
	let origin: URL;
	try {
		origin = new URL(apiOrigin);
		if (
			!['http:', 'https:'].includes(origin.protocol) ||
			origin.username ||
			origin.password ||
			origin.search ||
			origin.hash ||
			origin.pathname !== '/'
		)
			throw new Error();
	} catch {
		return problem(503, 'configuration_error', 'The API connection is not configured correctly.');
	}
	const headers = new Headers();
	for (const key of ['accept', 'content-type', 'cookie', 'x-csrf-token', 'if-match', 'origin']) {
		const value = request.headers.get(key);
		if (value) headers.set(key, value);
	}
	try {
		const body = ['GET', 'HEAD'].includes(request.method) ? undefined : await request.arrayBuffer();
		if (body && body.byteLength > 65536)
			return problem(413, 'payload_too_large', 'Request exceeds 64 KiB.');
		const response = await fetcher(new URL(url.pathname + url.search, origin), {
			method: request.method,
			headers,
			body,
			redirect: 'manual',
			signal: AbortSignal.any([request.signal, AbortSignal.timeout(8000)])
		});
		const outgoing = new Headers({
			'Content-Type': response.headers.get('Content-Type') ?? 'application/json',
			'Cache-Control': 'no-store'
		});
		for (const cookie of response.headers.getSetCookie()) outgoing.append('Set-Cookie', cookie);
		for (const key of ['x-request-id', 'retry-after']) {
			const value = response.headers.get(key);
			if (value) outgoing.set(key, value);
		}
		return new Response(response.body, { status: response.status, headers: outgoing });
	} catch {
		return problem(
			503,
			'backend_unavailable',
			'Cannot reach the stock service. Your data has not been replaced or reset.'
		);
	}
}
