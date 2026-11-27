export class ApiError extends Error {
	constructor(
		public status: number,
		message: string,
		public fields: Record<string, string> = {},
		public code = 'request_failed',
		public requestId = ''
	) {
		super(message);
	}
}
export async function request<T>(
	path: string,
	options: {
		method?: string;
		body?: unknown;
		csrf?: string;
		revision?: number;
		signal?: AbortSignal;
		fetcher?: typeof fetch;
	} = {}
): Promise<T> {
	const headers: Record<string, string> = { Accept: 'application/json' };
	if (options.body !== undefined) headers['Content-Type'] = 'application/json';
	if (options.csrf) headers['X-CSRF-Token'] = options.csrf;
	if (options.revision !== undefined) headers['If-Match'] = `"${options.revision}"`;
	const response = await (options.fetcher ?? fetch)(`/api/v1${path}`, {
		method: options.method ?? 'GET',
		credentials: 'same-origin',
		headers,
		body: options.body === undefined ? undefined : JSON.stringify(options.body),
		signal: options.signal
	});
	if (!response.ok) {
		let payload;
		try {
			payload = await response.json();
		} catch {
			/* upstream can fail without JSON */
		}
		throw new ApiError(
			response.status,
			payload?.error?.message ??
				(response.status === 404
					? 'This API capability is not available yet.'
					: 'The stock service is unavailable. Please try again.'),
			payload?.error?.field_errors ?? {},
			payload?.error?.code,
			payload?.error?.request_id
		);
	}
	if (response.status === 204) return undefined as T;
	return response.json();
}
