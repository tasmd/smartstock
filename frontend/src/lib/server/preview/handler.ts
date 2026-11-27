/** Development-only contract preview. Never imported in a production request path. */
import { z } from 'zod';
import seed from './fixtures.json';
import type {
	Product,
	Bin,
	Device,
	Location,
	Alert,
	Movement,
	Measurement,
	Resource,
	Session
} from '#lib/api/types.js';
import { schemas } from '#lib/api/validation.js';
const store = structuredClone(seed) as unknown as {
	products: Product[];
	bins: Bin[];
	devices: Device[];
	locations: Location[];
	alerts: Alert[];
	movements: Movement[];
	measurements: Measurement[];
};
const sessions = new Map<string, Session>();
const now = () => new Date().toISOString();
const json = (value: unknown, status = 200, headers: Record<string, string> = {}) =>
	new Response(JSON.stringify(value), {
		status,
		headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', ...headers }
	});
class Failure extends Error {
	constructor(
		public status: number,
		message: string,
		public code = 'invalid_request',
		public fields: Record<string, string> = {}
	) {
		super(message);
	}
}
function parse<T>(schema: z.ZodType<T>, raw: unknown): T {
	const result = schema.safeParse(raw);
	if (result.success) return result.data;
	throw new Failure(
		422,
		'Check the highlighted fields.',
		'validation_error',
		Object.fromEntries(result.error.issues.map((x) => [String(x.path[0] ?? 'form'), x.message]))
	);
}
function productStats(product: Product): Product {
	const bins = store.bins.filter((b) => b.product_id === product.id);
	const known = bins.filter((b) => b.quantity !== null);
	return {
		...product,
		quantity: known.length ? known.reduce((sum, b) => sum + (b.quantity ?? 0), 0) : null,
		assigned_bins: bins.length,
		unknown_bins: bins.filter((b) => b.quantity === null).length,
		stale_bins: bins.filter((b) => ['stale', 'offline'].includes(b.freshness)).length
	};
}
function page(items: Resource[], url: URL) {
	let result = items;
	const search = url.searchParams.get('search')?.trim().toLowerCase();
	if (search) result = result.filter((x) => JSON.stringify(x).toLowerCase().includes(search));
	for (const key of ['bin_id', 'product_id', 'device_id', 'location_id'] as const) {
		const value = url.searchParams.get(key);
		if (value)
			result = result.filter(
				(x) => key in x && (x as unknown as Record<string, unknown>)[key] === value
			);
	}
	const status = url.searchParams.get('status');
	if (status && status !== 'all')
		result = result.filter((x) =>
			'stock_status' in x
				? x.stock_status === status
				: 'status' in x
					? x.status === status
					: 'archived_at' in x
						? status === 'archived'
							? !!x.archived_at
							: !x.archived_at
						: true
		);
	const state = url.searchParams.get('state');
	if (state && state !== 'all') result = result.filter((x) => 'state' in x && x.state === state);
	for (const key of ['from', 'to']) {
		const raw = url.searchParams.get(key);
		if (!raw) continue;
		const bound = Date.parse(raw);
		if (!Number.isFinite(bound)) throw new Failure(422, 'Use a valid date range.');
		result = result.filter((x) => {
			const value =
				'measured_at' in x
					? x.measured_at
					: 'occurred_at' in x
						? x.occurred_at
						: 'opened_at' in x
							? x.opened_at
							: null;
			return !value || (key === 'from' ? Date.parse(value) >= bound : Date.parse(value) < bound);
		});
	}
	const p = Number(url.searchParams.get('page') ?? 1),
		size = Number(url.searchParams.get('page_size') ?? 20);
	if (!Number.isInteger(p) || p < 1 || !Number.isInteger(size) || size < 1 || size > 100)
		throw new Failure(422, 'Invalid page or page size.');
	return {
		items: result.slice((p - 1) * size, p * size),
		total: result.length,
		page: p,
		page_size: size
	};
}
export async function handlePreview(request: Request): Promise<Response> {
	try {
		const url = new URL(request.url),
			parts = url.pathname.replace('/api/v1/', '').split('/');
		const method = request.method;
		const unsafe = !['GET', 'HEAD'].includes(method);
		if (unsafe && request.headers.get('Origin') !== url.origin)
			throw new Failure(403, 'The request origin could not be verified.', 'invalid_origin');
		if (parts.join('/') === 'auth/login' && method === 'POST') {
			const body = await request.json();
			if (body.email !== 'preview@smartstock.local' || body.password !== 'preview-only')
				throw new Failure(
					401,
					'Use the preview credentials shown on this page.',
					'invalid_credentials'
				);
			const id = crypto.randomUUID(),
				session: Session = {
					user: {
						id: 'preview-admin',
						name: 'Alex Morgan',
						email: 'preview@smartstock.local',
						role: 'admin',
						workspace_id: 'preview-lab'
					},
					csrf_token: crypto.randomUUID()
				};
			sessions.set(id, session);
			return json(session, 200, {
				'Set-Cookie': `smartstock_preview_session=${id}; HttpOnly; SameSite=Lax; Path=/`
			});
		}
		const id =
			request.headers.get('Cookie')?.match(/(?:^|;\s*)smartstock_preview_session=([^;]+)/)?.[1] ??
			'';
		const session = sessions.get(id);
		if (!session) throw new Failure(401, 'Sign in to open this workspace.', 'unauthenticated');
		if (unsafe && request.headers.get('X-CSRF-Token') !== session.csrf_token)
			throw new Failure(403, 'Refresh your session and try again.', 'invalid_csrf');
		const key = parts[0] as keyof typeof store;
		if (method === 'GET' && key === ('me' as string)) return json(session);
		if (parts.join('/') === 'auth/logout' && method === 'POST') {
			sessions.delete(id);
			return new Response(null, {
				status: 204,
				headers: {
					'Set-Cookie': 'smartstock_preview_session=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax'
				}
			});
		}
		if (method === 'GET' && parts.join('/') === 'dashboard/overview') {
			const products = store.products.filter((p) => !p.archived_at),
				bins = store.bins;
			return json({
				summary: {
					product_count: products.length,
					bin_count: bins.length,
					assigned_bin_count: bins.filter((b) => b.product_id).length,
					low_bin_count: bins.filter((b) => b.stock_status === 'low').length,
					out_bin_count: bins.filter((b) => b.stock_status === 'out').length,
					unknown_bin_count: bins.filter((b) => b.quantity === null).length,
					online_device_count: store.devices.filter((d) => d.status === 'online').length,
					device_count: store.devices.length,
					active_alert_count: store.alerts.filter((a) => a.state === 'active').length,
					updated_at: '2026-11-27T18:00:00Z'
				},
				bins: bins.slice(0, 6),
				alerts: store.alerts.filter((a) => a.state === 'active').slice(0, 5),
				movements: [...store.movements].reverse().slice(0, 6),
				history: store.measurements.filter((m) => m.bin_id === 'bin-1').slice(-48)
			});
		}
		if (method === 'GET' && parts[0] === 'settings')
			return json({
				workspace_name: 'SmartStock Lab',
				timezone: 'UTC',
				locale: 'en',
				api_version: 'v1 draft ? preview',
				database: 'unknown',
				broker: 'unknown',
				ingestion: 'unknown',
				last_ingest_at: null
			});
		if (!(key in store))
			throw new Failure(404, 'This capability is not included in the preview.', 'not_found');
		if (method === 'GET') {
			let items: Resource[] =
				key === 'products' ? store.products.map(productStats) : [...store[key]];
			if (parts[1]) {
				const item = items.find((x) => x.id === parts[1]);
				if (!item) throw new Failure(404, 'This record does not exist.', 'not_found');
				return json(item);
			}
			if (key === 'products' && !url.searchParams.has('status'))
				items = items.filter((x) => !('archived_at' in x) || !x.archived_at);
			if (key === 'measurements' || key === 'movements') items.reverse();
			return json(page(items, url));
		}
		if (key === 'alerts' && parts[2] === 'acknowledge' && method === 'POST') {
			const alert = store.alerts.find((a) => a.id === parts[1]);
			if (!alert) throw new Failure(404, 'Alert not found.');
			if (!alert.acknowledged_at) {
				alert.acknowledged_at = now();
				alert.acknowledged_by = session.user.name;
			}
			return json(alert);
		}
		if (session.user.role !== 'admin')
			throw new Failure(403, 'Administrator access is required.', 'forbidden');
		if (key === 'products' && parts[1]) {
			const product = store.products.find((p) => p.id === parts[1]);
			if (!product) throw new Failure(404, 'Product not found.');
			if (request.headers.get('If-Match') !== `"${product.revision}"`)
				throw new Failure(409, 'This product changed. Refresh before saving.', 'stale_revision');
			if (parts[2] === 'archive' && method === 'POST') {
				if (store.bins.some((b) => b.product_id === product.id))
					throw new Failure(
						409,
						'Unassign this product from its bins before archiving.',
						'active_assignment'
					);
				product.archived_at = now();
				product.revision++;
				return json(productStats(product));
			}
			if (method === 'PATCH') {
				const body = parse(schemas.products, await request.json());
				if (
					body.unit_mass_g !== product.unit_mass_g &&
					store.bins.some((b) => b.product_id === product.id)
				)
					throw new Failure(
						409,
						'Unit mass changes require a new bin baseline.',
						'rebaseline_required'
					);
				if (
					store.products.some(
						(p) => p.id !== product.id && p.sku.toLowerCase() === body.sku.toLowerCase()
					)
				)
					throw new Failure(409, 'A product already uses this SKU.', 'duplicate_sku', {
						sku: 'Choose a unique SKU.'
					});
				Object.assign(product, body, { revision: product.revision + 1 });
				store.bins
					.filter((b) => b.product_id === product.id)
					.forEach((b) => (b.product_name = product.name));
				return json(productStats(product));
			}
		}
		if (key === 'bins' && parts[2] === 'assignment' && method === 'POST') {
			const bin = store.bins.find((b) => b.id === parts[1]);
			if (!bin) throw new Failure(404, 'Bin not found.');
			const body = parse(schemas.assignment, await request.json());
			if (bin.revision !== body.expected_revision)
				throw new Failure(
					409,
					'The assignment changed. Refresh before configuring.',
					'stale_revision'
				);
			const product = store.products.find((p) => p.id === body.product_id && !p.archived_at),
				device = store.devices.find((d) => d.id === body.device_id);
			if (!product || !device) throw new Failure(404, 'Choose an available product and device.');
			if (device.bin_id && device.bin_id !== bin.id)
				throw new Failure(409, 'This device is assigned to another bin.', 'device_assigned');
			if (device.calibration_status !== 'verified')
				throw new Failure(
					409,
					'Verified calibration is required before assignment.',
					'uncalibrated'
				);
			if (body.tare_g >= bin.capacity_g)
				throw new Failure(422, 'Tare must be below gross capacity.', 'validation_error', {
					tare_g: 'Reduce tare below capacity.'
				});
			const old = store.devices.find((d) => d.id === bin.device_id);
			if (old) old.bin_id = null;
			device.bin_id = bin.id;
			Object.assign(bin, {
				product_id: product.id,
				product_name: product.name,
				device_id: device.id,
				device_label: device.label,
				source: device.source,
				tare_g: body.tare_g,
				minimum: body.minimum,
				unit_mass_g: product.unit_mass_g,
				revision: bin.revision + 1,
				assignment_revision: (bin.assignment_revision ?? 0) + 1,
				calibration_revision: 1,
				quantity: null,
				gross_weight_g: null,
				net_weight_g: null,
				stock_status: 'unknown',
				quality: 'unknown',
				freshness: 'never_seen',
				measured_at: null
			});
			return json(bin);
		}
		if (method !== 'POST' || parts.length !== 1)
			throw new Failure(
				405,
				'This operation is not available in the preview.',
				'method_not_allowed'
			);
		const body = await request.json(),
			idNew = crypto.randomUUID();
		if (key === 'products') {
			const data = parse(schemas.products, body);
			if (store.products.some((p) => p.sku.toLowerCase() === data.sku.toLowerCase()))
				throw new Failure(409, 'A product already uses this SKU.', 'duplicate_sku', {
					sku: 'Choose a unique SKU.'
				});
			const value: Product = {
				...data,
				id: idNew,
				revision: 1,
				archived_at: null,
				quantity: null,
				assigned_bins: 0,
				unknown_bins: 0,
				stale_bins: 0
			};
			store.products.push(value);
			return json(value, 201);
		}
		if (key === 'locations') {
			const data = parse(schemas.locations, body);
			if (store.locations.some((l) => l.code.toLowerCase() === data.code.toLowerCase()))
				throw new Failure(409, 'Location code already exists.', 'duplicate_code', {
					code: 'Choose a unique code.'
				});
			const value: Location = { ...data, id: idNew, bin_count: 0 };
			store.locations.push(value);
			return json(value, 201);
		}
		if (key === 'devices') {
			const data = parse(schemas.devices, body);
			if (store.devices.some((d) => d.external_id === data.external_id))
				throw new Failure(409, 'Device ID already exists.', 'duplicate_device', {
					external_id: 'Choose a unique device ID.'
				});
			const value: Device = {
				...data,
				id: idNew,
				bin_id: null,
				status: 'never_seen',
				calibration_status: 'uncalibrated',
				last_seen_at: null,
				last_valid_at: null,
				firmware_version: null,
				rssi_dbm: null
			};
			store.devices.push(value);
			return json(value, 201);
		}
		if (key === 'bins') {
			const data = parse(schemas.bins, body),
				location = store.locations.find((l) => l.id === data.location_id);
			if (!location)
				throw new Failure(422, 'Choose an existing location.', 'validation_error', {
					location_id: 'Location not found.'
				});
			if (store.bins.some((b) => b.code.toLowerCase() === data.code.toLowerCase()))
				throw new Failure(409, 'Bin code already exists.', 'duplicate_code', {
					code: 'Choose a unique code.'
				});
			const value: Bin = {
				...data,
				id: idNew,
				location_name: location.name,
				revision: 1,
				product_id: null,
				product_name: null,
				device_id: null,
				device_label: null,
				source: null,
				quantity: null,
				gross_weight_g: null,
				net_weight_g: null,
				tare_g: 0,
				unit_mass_g: null,
				minimum: 0,
				stock_status: 'unknown',
				freshness: 'never_seen',
				quality: 'unknown',
				measured_at: null,
				assignment_revision: null,
				calibration_revision: null
			};
			store.bins.push(value);
			location.bin_count++;
			return json(value, 201);
		}
		throw new Failure(405, 'This operation is unavailable.');
	} catch (error) {
		const e =
			error instanceof Failure ? error : new Failure(422, 'The preview request could not be read.');
		return json(
			{
				error: {
					code: e.code,
					message: e.message,
					field_errors: e.fields,
					request_id: crypto.randomUUID()
				}
			},
			e.status
		);
	}
}
