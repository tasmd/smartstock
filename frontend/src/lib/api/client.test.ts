import { describe, it, expect, vi } from 'vitest';
import { request, ApiError } from './client';
import { quantity, safeReturn } from '#lib/format.js';
describe('API transport', () => {
	it('sends cookie/CSRF and revision without automatic mutation retries', async () => {
		const fetcher = vi.fn().mockResolvedValue(Response.json({ id: 'saved' }));
		await request('/products/one', {
			method: 'PATCH',
			body: { name: 'Bolt' },
			csrf: 'session-csrf',
			revision: 3,
			fetcher
		});
		expect(fetcher).toHaveBeenCalledTimes(1);
		expect(fetcher.mock.calls[0][1]).toMatchObject({
			method: 'PATCH',
			credentials: 'same-origin',
			headers: { 'X-CSRF-Token': 'session-csrf', 'If-Match': '"3"' }
		});
	});
	it('keeps field errors and request identifiers for correction', async () => {
		const fetcher = vi.fn().mockResolvedValue(
			Response.json(
				{
					error: {
						code: 'duplicate_sku',
						message: 'SKU already exists',
						field_errors: { sku: 'Choose another SKU' },
						request_id: 'request-1'
					}
				},
				{ status: 409 }
			)
		);
		try {
			await request('/products', { method: 'POST', fetcher });
			throw new Error('Expected rejection');
		} catch (e) {
			expect(e).toBeInstanceOf(ApiError);
			expect(e).toMatchObject({
				status: 409,
				fields: { sku: 'Choose another SKU' },
				requestId: 'request-1'
			});
		}
	});
	it('handles 204 without attempting JSON', async () => {
		await expect(
			request('/auth/logout', {
				method: 'POST',
				fetcher: vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
			})
		).resolves.toBeUndefined();
	});
	it('does not turn missing API data into empty success', async () => {
		await expect(
			request('/bins', {
				fetcher: vi.fn().mockResolvedValue(new Response('upstream unavailable', { status: 503 }))
			})
		).rejects.toMatchObject({ status: 503 });
	});
});
it('distinguishes unknown quantity from empty stock', () => {
	expect(quantity(null)).toBe('Unknown');
	expect(quantity(0)).toBe('0');
});
it.each(['//evil.example', 'https://evil.example', '/\\evil.example', '/safe\nheader'])(
	'rejects unsafe return target %s',
	(target) => expect(safeReturn(target)).toBe('/')
);
