<script lang="ts">
	import { onMount, getContext } from 'svelte';
	let ready = $state(false);
	onMount(() => {
		ready = true;
	});
	import { browser } from '$app/env';
	import { goto, invalidateAll } from '$app/navigation';
	import { page } from '$app/state';
	import {
		Plus,
		Search,
		ArrowUpRight,
		ChevronLeft,
		ChevronRight,
		Check,
		SlidersHorizontal,
		RefreshCw,
		Boxes,
		ShieldCheck
	} from '@lucide/svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/native-select/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import type { PageProps } from './$types';
	import type {
		Page as ApiPage,
		Resource,
		Settings,
		Product,
		Bin,
		Device,
		Location,
		Movement,
		Alert,
		Measurement
	} from '#lib/api/types.js';
	import { ApiError, request } from '#lib/api/client.js';
	import { startPolling } from '#lib/api/poll.js';
	import type { FormKind } from '#lib/api/validation.js';
	import { date, mass, quantity, label } from '#lib/format.js';
	import Status from '#lib/components/Status.svelte';
	import Problem from '#lib/components/Problem.svelte';
	import ResourceForm from '#lib/components/ResourceForm.svelte';
	let { data }: PageProps = $props();
	const connection = getContext<{ ok: boolean }>('smartstock-api');
	let content = $state<ApiPage<Resource> | Settings | null>(null),
		problem = $state<string | null>(null),
		formOpen = $state(false),
		notice = $state(''),
		pending = $state('');
	const descriptions: Record<string, string> = {
		inventory: 'Know what is on every shelf, and how recent the reading is.',
		products: 'The items you track, with weights and stock thresholds.',
		locations: 'Organize your workspace into clear physical storage areas.',
		bins: 'Your physical weighing stations, assignments and latest estimates.',
		devices: 'Keep an eye on every connection, from simulator to sensor.',
		movements: 'An append-only record of accepted stock changes.',
		alerts: 'Review stock and sensor conditions. Acknowledgement keeps the incident open.',
		history: 'Recorded measurements with weight, quantity and data quality.',
		settings: 'Workspace information, account permissions and service status.'
	};
	const titles: Record<string, string> = {
		inventory: 'Inventory',
		products: 'Products',
		locations: 'Locations',
		bins: 'Bins',
		devices: 'Devices',
		movements: 'Movements',
		alerts: 'Alerts',
		history: 'Measurement history',
		settings: 'Settings'
	};
	const singular: Record<string, string> = {
		products: 'product',
		locations: 'location',
		bins: 'bin',
		devices: 'device'
	};
	let listing = $derived(content && 'items' in content ? (content as ApiPage<Resource>) : null);
	let settings = $derived(content && 'workspace_name' in content ? (content as Settings) : null);
	let canCreate = $derived(!!singular[data.section] && data.session?.user.role === 'admin');
	$effect(() => {
		content = data.content;
		problem = data.problem;
		notice = '';
	});
	$effect(() => {
		if (browser && page.url.searchParams.get('new') === '1') {
			formOpen = true;
			const url = new URL(page.url.href);
			url.searchParams.delete('new');
			void goto(url, { replaceState: true });
		}
	});
	$effect(() => {
		const endpoint = data.endpoint;
		if (!browser || !data.session || data.section === 'settings') return;
		return startPolling(async (signal) => {
			try {
				content = await request<ApiPage<Resource>>(endpoint, { signal });
				problem = null;
				connection.ok = true;
			} catch (e) {
				if (!signal.aborted) connection.ok = false;
				if (e instanceof ApiError && e.status === 401) {
					content = null;
					void goto('/login');
				}
				if (!signal.aborted) problem = e instanceof Error ? e.message : 'Connection lost.';
				throw e;
			}
		});
	});
	async function acknowledge(id: string) {
		pending = id;
		try {
			await request(`/alerts/${id}/acknowledge`, {
				method: 'POST',
				csrf: data.session?.csrf_token
			});
			await invalidateAll();
			notice = 'Alert acknowledged. The active condition is unchanged.';
		} catch (e) {
			problem = e instanceof Error ? e.message : 'Could not acknowledge alert.';
		} finally {
			pending = '';
		}
	}
	function filters(event: SubmitEvent) {
		event.preventDefault();
		const query = new URLSearchParams();
		for (const [key, value] of new FormData(event.currentTarget as HTMLFormElement)) {
			if (typeof value === 'string' && value.trim())
				query.set(key, key === 'from' || key === 'to' ? `${value}T00:00:00Z` : value.trim());
		}
		void goto(`?${query}`);
	}
	function pageHref(p: number) {
		const query = new URLSearchParams(page.url.search);
		query.set('page', String(p));
		return `?${query}`;
	}
	async function saved() {
		await invalidateAll();
		notice = 'Saved to this workspace.';
	}
</script>

<div class="page-heading">
	<div>
		<div class="eyebrow">
			{['devices', 'movements', 'alerts', 'history'].includes(data.section)
				? 'MONITORING'
				: 'WORKSPACE'}
		</div>
		<h1>{titles[data.section]}</h1>
		<p>{descriptions[data.section]}</p>
	</div>
	{#if canCreate}<Button disabled={!ready} onclick={() => (formOpen = true)}>
			<Plus size={15} />
			{data.section === 'devices' ? 'Register device' : `Add ${singular[data.section]}`}
		</Button>{:else}<Button variant="outline" onclick={() => invalidateAll()}>
			<RefreshCw size={14} /> Refresh
		</Button>{/if}
</div>
{#if notice}<p class="success-notice" role="status">
		<Check size={15} />{notice}
	</p>{/if}{#if problem && content}<p class="inline-error" role="alert">
		{problem} Showing the last loaded snapshot.
	</p>{/if}
{#if settings}<div class="settings-grid">
		<section class="settings-panel">
			<h2>Workspace</h2>
			<p>Shared information for this inventory workspace.</p>
			<dl>
				<div>
					<dt>Name</dt>
					<dd>{settings.workspace_name}</dd>
				</div>
				<div>
					<dt>Display timezone</dt>
					<dd>{settings.timezone}</dd>
				</div>
				<div>
					<dt>Language</dt>
					<dd>{settings.locale === 'en' ? 'English' : 'French'}</dd>
				</div>
				<div>
					<dt>API version</dt>
					<dd>{settings.api_version}</dd>
				</div>
			</dl>
		</section>
		<section class="settings-panel">
			<h2>Your access</h2>
			<p>Permissions are enforced by the stock service.</p>
			<dl>
				<div>
					<dt>Signed in as</dt>
					<dd>{data.session?.user.name}</dd>
				</div>
				<div>
					<dt>Email</dt>
					<dd>{data.session?.user.email}</dd>
				</div>
				<div>
					<dt>Role</dt>
					<dd><Status value={data.session?.user.role ?? null} /></dd>
				</div>
			</dl>
			<div class="settings-hint">
				<ShieldCheck size={17} />Administration is limited to authorized accounts.
			</div>
		</section>
		<section class="settings-panel">
			<h2>Service status</h2>
			<p>Connectivity reports from the API. Unknown is not healthy.</p>
			<dl>
				{#each [{ name: 'Database', value: settings.database }, { name: 'MQTT broker', value: settings.broker }, { name: 'Ingestion worker', value: settings.ingestion }] as service}<div>
						<dt>{service.name}</dt>
						<dd><Status value={service.value} /></dd>
					</div>{/each}
				<div>
					<dt>Last ingestion</dt>
					<dd>{date(settings.last_ingest_at)}</dd>
				</div>
			</dl>
		</section>
		<section class="settings-panel">
			<h2>Appearance</h2>
			<p>
				Use the sun or moon button in the header to switch themes. Your preference stays on this
				browser.
			</p>
			<div class="appearance-sample">
				<div></div>
				<span>Default black / neutral<small>Official shadcn-svelte theme</small></span>
			</div>
		</section>
	</div>
{:else if listing}
	<section class="table-panel resource-table">
		<div class="filter-toolbar">
			<form onsubmit={filters} class="filter-form">
				<div class="search-field">
					<Search size={15} /><Input
						name="search"
						type="search"
						aria-label="Search {titles[data.section]}"
						placeholder="Search {titles[data.section].toLowerCase()}?"
						value={page.url.searchParams.get('search') ?? ''}
					/>
				</div>
				{#if ['inventory', 'bins', 'devices', 'products', 'alerts'].includes(data.section)}<Select.Root
						name={data.section === 'alerts' ? 'state' : 'status'}
						value={page.url.searchParams.get(data.section === 'alerts' ? 'state' : 'status') ?? ''}
						aria-label="Filter by status"
					>
						<Select.Option value="">
							All statuses
						</Select.Option>{#each data.section === 'alerts' ? ['active', 'resolved'] : data.section === 'devices' ? ['online', 'stale', 'offline', 'fault', 'never_seen'] : data.section === 'products' ? ['active', 'archived', 'all'] : ['normal', 'low', 'out', 'unknown'] as state}<Select.Option
								value={state}
							>
								{label(state)}
							</Select.Option>{/each}
					</Select.Root>{/if}
				{#if data.section === 'history' || data.section === 'movements'}<label class="date-filter">
						From (UTC)<Input
							name="from"
							type="date"
							value={page.url.searchParams.get('from')?.slice(0, 10) ?? ''}
						/>
					</label><label class="date-filter">
						Before (UTC)<Input
							name="to"
							type="date"
							value={page.url.searchParams.get('to')?.slice(0, 10) ?? ''}
						/>
					</label>{/if}<Button variant="outline" type="submit">
					<SlidersHorizontal size={14} /> Apply
				</Button>{#if page.url.search}<a class="clear-filter" href={page.url.pathname}>
						Clear
					</a>{/if}
			</form>
			<span class="result-count">{listing.total} {listing.total === 1 ? 'record' : 'records'}</span>
		</div>
		<Table.Root>
			<Table.Header>
				<Table.Row>
					{#if data.section === 'products'}<Table.Head>Product</Table.Head><Table.Head>
							SKU
						</Table.Head><Table.Head>Category</Table.Head><Table.Head>
							Unit mass
						</Table.Head><Table.Head class="text-right">Quantity</Table.Head><Table.Head>
							Assignment
						</Table.Head>
					{:else if ['bins', 'inventory'].includes(data.section)}<Table.Head>
							Product / bin
						</Table.Head><Table.Head>Location</Table.Head><Table.Head class="text-right">
							Quantity
						</Table.Head><Table.Head>Stock</Table.Head><Table.Head>
							Freshness
						</Table.Head><Table.Head>Source</Table.Head>
					{:else if data.section === 'devices'}<Table.Head>Device</Table.Head><Table.Head>
							Source
						</Table.Head><Table.Head>Connection</Table.Head><Table.Head>
							Calibration
						</Table.Head><Table.Head>Last contact</Table.Head>
					{:else if data.section === 'locations'}<Table.Head>Location</Table.Head><Table.Head>
							Code
						</Table.Head><Table.Head>Description</Table.Head><Table.Head class="text-right">
							Bins
						</Table.Head>
					{:else if data.section === 'alerts'}<Table.Head>Condition</Table.Head><Table.Head>
							Severity
						</Table.Head><Table.Head>State</Table.Head><Table.Head>Opened</Table.Head><Table.Head>
							Acknowledgement
						</Table.Head>
					{:else if data.section === 'movements'}<Table.Head>Product / bin</Table.Head><Table.Head>
							Movement
						</Table.Head><Table.Head class="text-right">Change</Table.Head><Table.Head
							class="text-right"
						>
							New quantity
						</Table.Head><Table.Head>Source</Table.Head><Table.Head>Time (UTC)</Table.Head>
					{:else}<Table.Head>Measured at (UTC)</Table.Head><Table.Head>Bin</Table.Head><Table.Head
							class="text-right"
						>
							Gross mass
						</Table.Head><Table.Head class="text-right">Net mass</Table.Head><Table.Head
							class="text-right"
						>
							Quantity
						</Table.Head><Table.Head>Quality</Table.Head><Table.Head>Source</Table.Head>{/if}
				</Table.Row>
			</Table.Header><Table.Body>
				{#each listing.items as row (row.id)}<Table.Row>
						{#if data.section === 'products'}{@const item = row as Product}<Table.Cell>
								<a href="/products/{item.id}" class="table-primary">
									{item.name}{#if item.archived_at}<small>Archived</small>{/if}
								</a>
							</Table.Cell><Table.Cell class="mono muted">{item.sku}</Table.Cell><Table.Cell
								class="muted"
							>
								{item.category || '—'}
							</Table.Cell><Table.Cell>{mass(item.unit_mass_g)}</Table.Cell><Table.Cell
								class="quantity-cell"
							>
								{quantity(item.quantity)}{#if item.stale_bins || item.unknown_bins}<small
										class="partial-label"
									>
										Partial / last known
									</small>{/if}
							</Table.Cell><Table.Cell>
								{item.assigned_bins
									? `${item.assigned_bins} bin${item.assigned_bins > 1 ? 's' : ''}`
									: 'Unassigned'}
							</Table.Cell>
						{:else if ['bins', 'inventory'].includes(data.section)}{@const item =
								row as Bin}<Table.Cell>
								<a href="/bins/{item.id}" class="table-primary">
									{data.section === 'bins'
										? item.code
										: (item.product_name ?? 'Unassigned bin')}<small>
										{data.section === 'bins' ? item.name : item.code}
									</small>
								</a>
							</Table.Cell><Table.Cell class="muted">{item.location_name}</Table.Cell><Table.Cell
								class="quantity-cell"
							>
								{quantity(item.quantity)}<small>{item.quantity !== null ? 'units' : ''}</small>
							</Table.Cell><Table.Cell><Status value={item.stock_status} /></Table.Cell><Table.Cell>
								<Status value={item.freshness} />
							</Table.Cell><Table.Cell><Status value={item.source} source /></Table.Cell>
						{:else if data.section === 'devices'}{@const item = row as Device}<Table.Cell>
								<a href="/devices/{item.id}" class="table-primary">
									{item.label}<small class="mono">{item.external_id}</small>
								</a>
							</Table.Cell><Table.Cell>
								<Status value={item.source} source />
							</Table.Cell><Table.Cell><Status value={item.status} /></Table.Cell><Table.Cell>
								<Status value={item.calibration_status} />
							</Table.Cell><Table.Cell class="muted">{date(item.last_seen_at)}</Table.Cell>
						{:else if data.section === 'locations'}{@const item = row as Location}<Table.Cell>
								<a class="table-primary" href="/bins?location_id={item.id}">{item.name}</a>
							</Table.Cell><Table.Cell class="mono muted">{item.code}</Table.Cell><Table.Cell
								class="muted"
							>
								{item.description || '—'}
							</Table.Cell><Table.Cell class="text-right">{item.bin_count}</Table.Cell>
						{:else if data.section === 'alerts'}{@const item = row as Alert}<Table.Cell>
								<a class="table-primary" href={item.bin_id ? `/bins/${item.bin_id}` : '/devices'}>
									{item.title}<small>{item.bin_code ?? 'Device'} · {item.message}</small>
								</a>
							</Table.Cell><Table.Cell><Status value={item.severity} /></Table.Cell><Table.Cell>
								<Status value={item.state} />
							</Table.Cell><Table.Cell class="muted">{date(item.opened_at)}</Table.Cell><Table.Cell>
								{#if item.acknowledged_at}<span class="acknowledged">
										<Check size={13} />
										{item.acknowledged_by}<small>{date(item.acknowledged_at)}</small>
									</span>{:else if data.session && data.session.user.role !== 'viewer'}<Button
										variant="outline"
										size="sm"
										disabled={!ready || pending === item.id}
										onclick={() => acknowledge(item.id)}
									>
										{pending === item.id ? 'Saving…' : 'Acknowledge'}
									</Button>{:else}<span class="muted">Not acknowledged</span>{/if}
							</Table.Cell>
						{:else if data.section === 'movements'}{@const item = row as Movement}<Table.Cell>
								<a class="table-primary" href="/bins/{item.bin_id}">
									{item.product_name}<small>{item.bin_code}</small>
								</a>
							</Table.Cell><Table.Cell>{label(item.kind)}</Table.Cell><Table.Cell
								class="quantity-cell"
							>
								{item.delta === null ? '—' : item.delta > 0 ? `+${item.delta}` : item.delta}
							</Table.Cell><Table.Cell class="quantity-cell">
								{quantity(item.quantity)}
							</Table.Cell><Table.Cell><Status value={item.source} source /></Table.Cell><Table.Cell
								class="muted"
							>
								{date(item.occurred_at)}
							</Table.Cell>
						{:else}{@const item = row as Measurement}<Table.Cell class="muted">
								{date(item.measured_at)}
							</Table.Cell><Table.Cell>
								<a class="table-primary" href="/bins/{item.bin_id}">{item.bin_code}</a>
							</Table.Cell><Table.Cell class="text-right">
								{mass(item.gross_weight_g)}
							</Table.Cell><Table.Cell class="text-right">
								{mass(item.net_weight_g)}
							</Table.Cell><Table.Cell class="quantity-cell">
								{quantity(item.quantity)}
							</Table.Cell><Table.Cell><Status value={item.quality} /></Table.Cell><Table.Cell>
								<Status value={item.source} source />
							</Table.Cell>{/if}
					</Table.Row>{/each}
			</Table.Body>
		</Table.Root>
		{#if !listing.items.length}<div class="empty-state">
				<Boxes size={30} />
				<h2>No {titles[data.section].toLowerCase()} to show</h2>
				<p>
					{page.url.search
						? 'Try a different filter, or clear your search.'
						: 'Records will appear here as your workspace grows.'}
				</p>
				{#if canCreate}<Button disabled={!ready} onclick={() => (formOpen = true)}>
						<Plus size={14} /> Add {singular[data.section]}
					</Button>{/if}
			</div>{/if}
		<div class="pagination">
			<span>
				{listing.total
					? `${(listing.page - 1) * listing.page_size + 1}–${Math.min(listing.page * listing.page_size, listing.total)} of ${listing.total} records`
					: '0 records'}
			</span>
			<div>
				<Button
					href={pageHref(listing.page - 1)}
					disabled={listing.page <= 1}
					variant="outline"
					size="sm"
				>
					<ChevronLeft size={14} />Previous
				</Button><span>Page {listing.page}</span><Button
					href={pageHref(listing.page + 1)}
					disabled={listing.page * listing.page_size >= listing.total}
					variant="outline"
					size="sm"
				>
					Next<ChevronRight size={14} />
				</Button>
			</div>
		</div>
	</section>
{:else}<Problem message={problem ?? 'No data is available.'} retry={() => invalidateAll()} />{/if}
{#if canCreate}<ResourceForm
		bind:open={formOpen}
		kind={data.section as FormKind}
		title={data.section === 'devices' ? 'Register device' : `Add ${singular[data.section]}`}
		endpoint={`/${data.section}`}
		session={data.session}
		options={{ locations: data.locations.map((l) => ({ value: l.id, label: l.name })) }}
		onSaved={saved}
	/>{/if}
