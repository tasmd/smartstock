<script lang="ts">
	import { onMount, getContext } from 'svelte';
	let ready = $state(false);
	onMount(() => {
		ready = true;
	});
	import { browser } from '$app/env';
	import { goto, invalidateAll } from '$app/navigation';
	import {
		ArrowLeft,
		ArrowUpRight,
		Pencil,
		Archive,
		Radio,
		Package,
		Scale,
		Info
	} from '@lucide/svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Dialog from '#lib/components/ui/dialog/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import type { PageProps } from './$types';
	import type { Bin, Product, Device, Page as ApiPage, Measurement } from '#lib/api/types.js';
	import { ApiError, request } from '#lib/api/client.js';
	import { startPolling } from '#lib/api/poll.js';
	import { date, mass, quantity, label } from '#lib/format.js';
	import Status from '#lib/components/Status.svelte';
	import StockChart from '#lib/components/StockChart.svelte';
	import Problem from '#lib/components/Problem.svelte';
	import ResourceForm from '#lib/components/ResourceForm.svelte';
	let { data }: PageProps = $props();
	const connection = getContext<{ ok: boolean }>('smartstock-api');
	let item = $state<Bin | Product | Device | null>(null),
		history = $state<Measurement[]>([]),
		problem = $state<string | null>(null),
		formOpen = $state(false),
		archiveOpen = $state(false),
		pending = $state(false),
		notice = $state('');
	let bin = $derived(data.section === 'bins' ? (item as Bin | null) : null),
		product = $derived(data.section === 'products' ? (item as Product | null) : null),
		device = $derived(data.section === 'devices' ? (item as Device | null) : null);
	let title = $derived(
		bin ? `Bin ${bin.code}` : (product?.name ?? device?.label ?? 'Item details')
	);
	$effect(() => {
		item = data.item;
		history = data.history;
		problem = data.problem;
	});
	$effect(() => {
		const endpoint = data.endpoint;
		if (!browser || !data.session) return;
		return startPolling(async (signal) => {
			try {
				const next = await request<Bin | Product | Device>(endpoint, { signal });
				if (data.section === 'bins') {
					const records = await request<ApiPage<Measurement>>(
						`/measurements?bin_id=${encodeURIComponent(next.id)}&page_size=48`,
						{ signal }
					);
					history = records.items;
				}
				item = next;
				problem = null;
				connection.ok = true;
			} catch (e) {
				if (!signal.aborted) connection.ok = false;
				if (e instanceof ApiError && e.status === 401) {
					item = null;
					void goto('/login');
				}
				if (!signal.aborted) problem = e instanceof Error ? e.message : 'Connection lost.';
				throw e;
			}
		});
	});
	function saved() {
		notice = 'Configuration saved. A new assignment waits for a stable baseline.';
		void invalidateAll();
	}
	async function archive() {
		if (!product || !data.session) return;
		pending = true;
		try {
			await request(`/products/${product.id}/archive`, {
				method: 'POST',
				csrf: data.session.csrf_token,
				revision: product.revision
			});
			await goto('/products');
			await invalidateAll();
		} catch (e) {
			problem = e instanceof Error ? e.message : 'Could not archive product.';
		} finally {
			pending = false;
			archiveOpen = false;
		}
	}
</script>

<a class="back-link" href="/{data.section}"><ArrowLeft size={14} /> Back to {data.section}</a>
<div class="page-heading detail-heading">
	<div>
		<div class="eyebrow">
			{bin ? 'WEIGHING STATION' : product ? 'PRODUCT CATALOG' : 'DEVICE REGISTRY'}
		</div>
		<h1>{title}</h1>
		<p>
			{bin
				? `${bin.name} · ${bin.location_name}`
				: product
					? `${product.sku} · ${product.category || 'Uncategorized'}`
					: device?.external_id}
		</p>
	</div>
	{#if data.session?.user.role === 'admin'}<div class="heading-actions">
			{#if product}<Button
					variant="outline"
					onclick={() => (archiveOpen = true)}
					disabled={!ready || !!product.archived_at}
				>
					<Archive size={14} /> Archive
				</Button><Button disabled={!ready} onclick={() => (formOpen = true)}>
					<Pencil size={14} /> Edit product
				</Button>{:else if bin}<Button disabled={!ready} onclick={() => (formOpen = true)}>
					<Pencil size={14} /> Configure assignment
				</Button>{/if}
		</div>{/if}
</div>
{#if notice}<div class="success-notice" role="status">{notice}</div>{/if}{#if problem && item}<div
		class="inline-error"
		role="alert"
	>
		{problem} Last loaded values are retained.
	</div>{/if}
{#if bin}<div class="bin-metrics">
		<div class="primary-quantity">
			<span>Latest accepted quantity</span><strong>
				{quantity(bin.quantity)}{#if bin.quantity !== null}<small>units</small>{/if}
			</strong>
			<div class="badge-row">
				<Status value={bin.stock_status} /><Status value={bin.freshness} /><Status
					value={bin.source}
					source
				/>
			</div>
			<p>{date(bin.measured_at)}</p>
		</div>
		<div class="weight-metric">
			<Scale size={19} /><span>Net mass</span><strong>{mass(bin.net_weight_g)}</strong><small>
				Gross {mass(bin.gross_weight_g)} ? tare {mass(bin.tare_g)}
			</small>
		</div>
		<div class="weight-metric">
			<Package size={19} /><span>Stock threshold</span><strong>
				{bin.minimum}<small> units</small>
			</strong><small>Low at or below the minimum</small>
		</div>
	</div>
	<div class="detail-grid">
		<Card.Root>
			<Card.Header>
				<div class="card-title-row">
					<div>
						<Card.Title>Quantity history</Card.Title><Card.Description>
							Recorded samples for {bin.code}; current estimate is shown above.
						</Card.Description>
					</div>
					<Status value={bin.quality} />
				</div>
			</Card.Header><Card.Content><StockChart measurements={history} /></Card.Content>
		</Card.Root>
		<section class="settings-panel">
			<h2>Assignment & configuration</h2>
			<dl>
				<div>
					<dt>Product</dt>
					<dd>
						{#if bin.product_id}<a href="/products/{bin.product_id}">
								{bin.product_name}<ArrowUpRight size={12} />
							</a>{:else}Unassigned{/if}
					</dd>
				</div>
				<div>
					<dt>Device</dt>
					<dd>
						{#if bin.device_id}<a href="/devices/{bin.device_id}">
								{bin.device_label}<ArrowUpRight size={12} />
							</a>{:else}Unassigned{/if}
					</dd>
				</div>
				<div>
					<dt>Unit mass</dt>
					<dd>{mass(bin.unit_mass_g)}</dd>
				</div>
				<div>
					<dt>Gross capacity</dt>
					<dd>{mass(bin.capacity_g)}</dd>
				</div>
				<div>
					<dt>Assignment revision</dt>
					<dd>{bin.assignment_revision ?? 'Not assigned'}</dd>
				</div>
				<div>
					<dt>Calibration revision</dt>
					<dd>{bin.calibration_revision ?? 'Not verified'}</dd>
				</div>
			</dl>
		</section>
	</div>
	<div class="detail-note">
		<Info size={17} />
		<p>
			Connectivity and measurement quality are separate from stock level. Offline or invalid
			readings retain the last accepted quantity; unknown stock is never treated as zero.
		</p>
	</div>
	<div class="detail-links">
		<Button variant="outline" href="/movements?bin_id={bin.id}">
			Movement ledger <ArrowUpRight size={14} />
		</Button><Button variant="outline" href="/history?bin_id={bin.id}">
			Measurement records <ArrowUpRight size={14} />
		</Button><Button variant="outline" href="/alerts?bin_id={bin.id}">
			Related alerts <ArrowUpRight size={14} />
		</Button>
	</div>
	<ResourceForm
		bind:open={formOpen}
		kind="assignment"
		title="Configure bin {bin.code}"
		endpoint={`/bins/${bin.id}/assignment`}
		session={data.session}
		initial={{
			expected_revision: bin.revision,
			product_id: bin.product_id ?? '',
			device_id: bin.device_id ?? '',
			tare_g: bin.tare_g,
			minimum: bin.minimum,
			reason: ''
		}}
		options={{
			products: data.products
				.filter((p) => !p.archived_at)
				.map((p) => ({ value: p.id, label: `${p.sku} · ${p.name}` })),
			devices: data.devices.map((d) => ({
				value: d.id,
				label: `${d.label} · ${d.calibration_status}${d.bin_id && d.bin_id !== bin.id ? ' · assigned elsewhere' : ''}`
			}))
		}}
		onSaved={saved}
	/>
{:else if product}<div class="settings-grid">
		<section class="settings-panel">
			<h2>Catalog details</h2>
			<dl>
				<div>
					<dt>SKU</dt>
					<dd class="mono">{product.sku}</dd>
				</div>
				<div>
					<dt>Category</dt>
					<dd>{product.category || 'Not set'}</dd>
				</div>
				<div>
					<dt>Unit mass</dt>
					<dd>{mass(product.unit_mass_g)}</dd>
				</div>
				<div>
					<dt>Default minimum</dt>
					<dd>{product.minimum} units</dd>
				</div>
				<div>
					<dt>Revision</dt>
					<dd>{product.revision}</dd>
				</div>
				<div>
					<dt>State</dt>
					<dd>{product.archived_at ? 'Archived' : 'Active'}</dd>
				</div>
			</dl>
			<p class="product-description">{product.description || 'No description added.'}</p>
		</section>
		<section class="settings-panel">
			<h2>Stock across bins</h2>
			<div class="product-total">
				{quantity(product.quantity)}<small>
					{product.quantity !== null ? 'estimated units' : ''}
				</small>
			</div>
			<p>
				{product.assigned_bins} assigned bins ? {product.unknown_bins} unknown ? {product.stale_bins}
				stale/offline
			</p>
			{#if product.unknown_bins || product.stale_bins}<div class="detail-note">
					<Info size={16} />
					<p>This total is partial or last known. Review individual bins before relying on it.</p>
				</div>{/if}<Button
				variant="outline"
				href="/inventory?search={encodeURIComponent(product.name)}"
			>
				View assigned bins <ArrowUpRight size={14} />
			</Button>
		</section>
	</div>
	<div class="detail-links">
		<Button variant="outline" href="/movements?product_id={product.id}">
			Product movements <ArrowUpRight size={14} />
		</Button>
	</div>
	<ResourceForm
		bind:open={formOpen}
		kind="products"
		title="Edit product"
		endpoint={`/products/${product.id}`}
		revision={product.revision}
		session={data.session}
		initial={product as unknown as Record<string, unknown>}
		onSaved={() => {
			notice = 'Product details saved.';
			void invalidateAll();
		}}
	/>
	<Dialog.Root bind:open={archiveOpen}>
		<Dialog.Content>
			<Dialog.Header>
				<Dialog.Title>Archive {product.name}?</Dialog.Title><Dialog.Description>
					Historical records are retained. Active bin assignments must be resolved before this
					product can be archived.
				</Dialog.Description>
			</Dialog.Header><Dialog.Footer>
				<Button variant="outline" onclick={() => (archiveOpen = false)}>Cancel</Button><Button
					variant="destructive"
					disabled={pending}
					onclick={archive}
				>
					{pending ? 'Archiving…' : 'Archive product'}
				</Button>
			</Dialog.Footer>
		</Dialog.Content>
	</Dialog.Root>
{:else if device}<div class="badge-row detail-badges">
		<Status value={device.status} /><Status value={device.source} source /><Status
			value={device.calibration_status}
		/>
	</div>
	<div class="settings-grid">
		<section class="settings-panel">
			<h2>Device information</h2>
			<dl>
				<div>
					<dt>External ID</dt>
					<dd class="mono">{device.external_id}</dd>
				</div>
				<div>
					<dt>Sensor type</dt>
					<dd>{label(device.sensor_type)}</dd>
				</div>
				<div>
					<dt>Reporting interval</dt>
					<dd>{device.expected_interval_s} s</dd>
				</div>
				<div>
					<dt>Firmware</dt>
					<dd>{device.firmware_version ?? 'Not reported'}</dd>
				</div>
				<div>
					<dt>RSSI</dt>
					<dd>{device.rssi_dbm === null ? 'Not reported' : `${device.rssi_dbm} dBm`}</dd>
				</div>
			</dl>
		</section>
		<section class="settings-panel">
			<h2>Connectivity & measurement</h2>
			<dl>
				<div>
					<dt>Last contact</dt>
					<dd>{date(device.last_seen_at)}</dd>
				</div>
				<div>
					<dt>Last valid reading</dt>
					<dd>{date(device.last_valid_at)}</dd>
				</div>
				<div>
					<dt>Calibration</dt>
					<dd>{label(device.calibration_status)}</dd>
				</div>
				<div>
					<dt>Assigned bin</dt>
					<dd>
						{#if device.bin_id}<a href="/bins/{device.bin_id}">
								View bin <ArrowUpRight size={12} />
							</a>{:else}Unassigned{/if}
					</dd>
				</div>
			</dl>
		</section>
	</div>
	<div class="detail-note">
		<Radio size={18} />
		<p>
			Remote tare and calibration commands are not available for this device. Verify calibration
			using the documented hardware workflow. Registering a device does not verify its measurements.
		</p>
	</div>
{:else}<Problem
		message={problem ?? 'This item could not be loaded.'}
		retry={() => invalidateAll()}
	/>{/if}
