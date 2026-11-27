import { beforeAll, describe, it, expect } from 'vitest';
import { handlePreview } from './handler';
let cookie = '',
	csrf = '';
async function call(
	path: string,
	method = 'GET',
	body?: unknown,
	headers: Record<string, string> = {}
) {
	return handlePreview(
		new Request('http://localhost/api/v1' + path, {
			method,
			headers: {
				Origin: 'http://localhost',
				'Content-Type': 'application/json',
				Cookie: cookie,
				'X-CSRF-Token': csrf,
				...headers
			},
			body: body === undefined ? undefined : JSON.stringify(body)
		})
	);
}
beforeAll(async () => {
	const response = await call('/auth/login', 'POST', {
		email: 'preview@smartstock.local',
		password: 'preview-only'
	});
	cookie = response.headers.get('Set-Cookie')!.split(';')[0];
	csrf = (await response.json()).csrf_token;
});
describe('development contract adapter', () => {
	it('requires a preview session and CSRF for mutation', async () => {
		expect((await call('/me', 'GET', undefined, { Cookie: '' })).status).toBe(401);
		expect((await call('/products', 'POST', {}, { 'X-CSRF-Token': '' })).status).toBe(403);
	});
	it('rejects invalid unit mass and duplicate SKU', async () => {
		const product = {
			sku: 'BOLT-M8',
			name: 'Duplicate',
			category: '',
			description: '',
			unit_mass_g: 50,
			minimum: 3
		};
		expect((await call('/products', 'POST', { ...product, unit_mass_g: 0 })).status).toBe(422);
		expect((await call('/products', 'POST', product)).status).toBe(409);
	});
	it('keeps a newly created product unknown until assigned and measured', async () => {
		const response = await call('/products', 'POST', {
			sku: 'NEW-TEST',
			name: 'New test part',
			category: 'Lab',
			description: '',
			unit_mass_g: 50,
			minimum: 3
		});
		expect(response.status).toBe(201);
		const product = await response.json();
		expect(product.quantity).toBeNull();
		expect(product.assigned_bins).toBe(0);
		const stale = await call(
			`/products/${product.id}`,
			'PATCH',
			{ sku: 'NEW-TEST', name: 'Edit', category: '', description: '', unit_mass_g: 50, minimum: 3 },
			{ 'If-Match': '"9"' }
		);
		expect(stale.status).toBe(409);
	});
	it('does not archive active assignments or mutate assigned unit mass', async () => {
		expect(
			(await call('/products/product-1/archive', 'POST', undefined, { 'If-Match': '"1"' })).status
		).toBe(409);
		const response = await call(
			'/products/product-1',
			'PATCH',
			{
				sku: 'BOLT-M8',
				name: 'Stainless steel bolts',
				category: 'Fasteners',
				description: '',
				unit_mass_g: 25,
				minimum: 5
			},
			{ 'If-Match': '"1"' }
		);
		expect(response.status).toBe(409);
	});
	it('acknowledges once without resolving an active incident', async () => {
		const first = await (await call('/alerts/alert-1/acknowledge', 'POST')).json();
		const second = await (await call('/alerts/alert-1/acknowledge', 'POST')).json();
		expect(first.state).toBe('active');
		expect(second.acknowledged_at).toBe(first.acknowledged_at);
	});
	it('preserves zero, unknown and offline last-known quantities separately', async () => {
		const bins = (await (await call('/bins?page_size=100')).json()).items;
		expect(bins.find((b: { id: string }) => b.id === 'bin-3').quantity).toBe(0);
		expect(bins.find((b: { id: string }) => b.id === 'bin-6').quantity).toBeNull();
		expect(bins.find((b: { id: string }) => b.id === 'bin-4')).toMatchObject({
			freshness: 'offline',
			quantity: 75
		});
	});
});
