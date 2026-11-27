import { describe, it, expect, vi } from 'vitest';
import { forward } from './proxy';
describe('same-origin API boundary', () => {
	it('rejects cross-origin mutations before contacting backend', async () => {
		const fetcher = vi.fn();
		const response = await forward(
			new Request('http://localhost/api/v1/products', {
				method: 'POST',
				headers: { Origin: 'https://other.test' },
				body: '{}'
			}),
			'http://127.0.0.1:9000',
			fetcher
		);
		expect(response.status).toBe(403);
		expect(fetcher).not.toHaveBeenCalled();
	});
	it.each([
		'file:///etc',
		'http://user:password@localhost',
		'http://localhost/api',
		'http://localhost?query=1'
	])('rejects invalid backend origin %s', async (origin) => {
		expect((await forward(new Request('http://localhost/api/v1/me'), origin, vi.fn())).status).toBe(
			503
		);
	});
	it('forwards session/CSRF and preserves cookies without adding admin credentials', async () => {
		const fetcher = vi
			.fn()
			.mockResolvedValue(
				Response.json(
					{ ok: true },
					{ headers: { 'Set-Cookie': 'smartstock_session=test; HttpOnly; Path=/' } }
				)
			);
		const response = await forward(
			new Request('http://localhost/api/v1/products', {
				method: 'POST',
				headers: {
					Origin: 'http://localhost',
					Cookie: 'smartstock_session=test',
					'X-CSRF-Token': 'csrf',
					'Content-Type': 'application/json'
				},
				body: '{}'
			}),
			'http://127.0.0.1:9000',
			fetcher
		);
		expect(fetcher.mock.calls[0][0].toString()).toBe('http://127.0.0.1:9000/api/v1/products');
		const headers = fetcher.mock.calls[0][1].headers as Headers;
		expect(headers.get('authorization')).toBeNull();
		expect(headers.get('cookie')).toBe('smartstock_session=test');
		expect(headers.get('x-csrf-token')).toBe('csrf');
		expect(response.headers.get('set-cookie')).toContain('HttpOnly');
		expect(response.headers.get('cache-control')).toBe('no-store');
	});
	it('returns unavailable on connection failure, without fixture fallback', async () => {
		const response = await forward(
			new Request('http://localhost/api/v1/me'),
			'http://127.0.0.1:9000',
			vi.fn().mockRejectedValue(new TypeError('connect refused'))
		);
		expect(response.status).toBe(503);
		expect((await response.json()).error.code).toBe('backend_unavailable');
	});
});
