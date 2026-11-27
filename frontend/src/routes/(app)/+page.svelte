<script lang="ts">
	import { getContext } from 'svelte';
	import { browser } from '$app/env';
	import { goto, invalidateAll } from '$app/navigation';
	import {
		ArrowUpRight,
		Package,
		Boxes,
		Radio,
		CircleAlert,
		ArrowRight,
		Plus,
		Clock3,
		ArrowDownLeft
	} from '@lucide/svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import type { PageProps } from './$types';
	import type { Overview } from '#lib/api/types.js';
	import { ApiError, request } from '#lib/api/client.js';
	import { startPolling } from '#lib/api/poll.js';
	import { date, quantity } from '#lib/format.js';
	import Status from '#lib/components/Status.svelte';
	import Problem from '#lib/components/Problem.svelte';
	import StockChart from '#lib/components/StockChart.svelte';
	let { data }: PageProps = $props();
	const connection = getContext<{ ok: boolean }>('smartstock-api');
	let overview = $state<Overview | null>(null),
		problem = $state<string | null>(null);
	$effect(() => {
		overview = data.overview;
		problem = data.problem;
	});
	$effect(() => {
		if (!browser || !data.session) return;
		return startPolling(async (signal) => {
			try {
				overview = await request<Overview>('/dashboard/overview', { signal });
				problem = null;
				connection.ok = true;
			} catch (error) {
				if (!signal.aborted) connection.ok = false;
				if (error instanceof ApiError && error.status === 401) {
					overview = null;
					void goto('/login');
				}
				if (!signal.aborted) problem = error instanceof Error ? error.message : 'Connection lost.';
				throw error;
			}
		});
	});
	let summary = $derived(overview?.summary);
</script>

<div class="page-heading">
	<div>
		<div class="eyebrow">WORKSPACE OVERVIEW</div>
		<h1>Every item. In view.</h1>
		<p>A clear picture of your stock, from shelf to signal.</p>
	</div>
	<div class="heading-actions">
		<Button variant="outline" href="/history">
			<Clock3 size={15} /> View history
		</Button>{#if data.session?.user.role === 'admin'}<Button href="/products?new=1">
				<Plus size={15} /> Add product
			</Button>
		{/if}
	</div>
</div>
{#if problem}<div class="inline-error" role="alert">
		{problem}{#if overview}
			Showing the last loaded snapshot.{/if}
	</div>{/if}
{#if overview && summary}
	<div class="metric-grid">
		{#each [{ label: 'Active products', value: summary.product_count, detail: 'Distinct items in your catalog', icon: Package, href: '/products' }, { label: 'Monitored bins', value: summary.assigned_bin_count, detail: `${summary.bin_count} total · ${summary.unknown_bin_count} unknown`, icon: Boxes, href: '/bins' }, { label: 'Needs attention', value: summary.low_bin_count + summary.out_bin_count, detail: `${summary.low_bin_count} low stock · ${summary.out_bin_count} out of stock`, icon: CircleAlert, href: '/alerts' }, { label: 'Devices online', value: `${summary.online_device_count} / ${summary.device_count}`, detail: 'Connectivity, independent of stock', icon: Radio, href: '/devices' }] as metric}<a
				href={metric.href}
				class="metric-card"
			>
				<div class="metric-label">{metric.label}<metric.icon size={17} /></div>
				<div class="metric-value">{metric.value}</div>
				<p>{metric.detail}</p>
				<ArrowUpRight size={14} class="metric-arrow" />
			</a>{/each}
	</div>
	<div class="overview-grid">
		<Card.Root class="chart-card">
			<Card.Header>
				<div class="card-title-row">
					<div>
						<Card.Title>Stock activity</Card.Title><Card.Description>
							Recorded quantity · {overview.history[0]?.bin_code ?? 'No bin selected'}
						</Card.Description>
					</div>
					<span class="period-label">Recorded samples · UTC</span>
				</div>
			</Card.Header><Card.Content>
				<StockChart measurements={overview.history} />
			</Card.Content><Card.Footer class="chart-footer">
				<span>
					<span class="legend-dot"></span>Estimated units · {overview.history[0]?.source ??
						'No source'}
				</span><a href={overview.history[0] ? `/bins/${overview.history[0].bin_id}` : '/bins'}>
					View bin <ArrowRight size={13} />
				</a>
			</Card.Footer>
		</Card.Root>
		<Card.Root class="attention-card">
			<Card.Header>
				<div class="card-title-row">
					<Card.Title>Attention queue</Card.Title><span class="count-pill">
						{summary.active_alert_count}
					</span>
				</div>
				<Card.Description>Stock and sensor conditions to review.</Card.Description>
			</Card.Header><Card.Content class="p-0">
				{#if overview.alerts.length}{#each overview.alerts.slice(0, 3) as alert}<a
							class="alert-summary"
							href="/alerts"
						>
							<span class="alert-icon {alert.severity}"><CircleAlert size={17} /></span><span>
								<strong>{alert.title}</strong><small>
									{alert.bin_code ?? 'Device'} · {date(alert.opened_at)}
								</small>
							</span><ArrowUpRight size={14} />
						</a>{/each}{:else}<div class="empty-inline">
						No active alerts. Your workspace is clear.
					</div>{/if}
			</Card.Content><Card.Footer class="attention-footer">
				<Button variant="outline" class="w-full" href="/alerts">
					Review all alerts <ArrowRight size={14} />
				</Button>
			</Card.Footer>
		</Card.Root>
	</div>
	<section class="table-panel">
		<div class="section-heading">
			<div>
				<h2>Inventory at a glance</h2>
				<p>Latest accepted quantities across your weighing stations.</p>
			</div>
			<Button variant="ghost" href="/inventory">View inventory <ArrowRight size={14} /></Button>
		</div>
		<Table.Root>
			<Table.Header>
				<Table.Row>
					<Table.Head>Product / bin</Table.Head><Table.Head>Location</Table.Head><Table.Head
						class="text-right"
					>
						Quantity
					</Table.Head><Table.Head>Stock</Table.Head><Table.Head>Freshness</Table.Head><Table.Head>
						Source
					</Table.Head><Table.Head><span class="sr-only">Details</span></Table.Head>
				</Table.Row>
			</Table.Header><Table.Body>
				{#each overview.bins as bin}<Table.Row>
						<Table.Cell>
							<a class="table-primary" href="/bins/{bin.id}">
								{bin.product_name ?? 'Unassigned bin'}<small>{bin.code}</small>
							</a>
						</Table.Cell><Table.Cell class="muted">{bin.location_name}</Table.Cell><Table.Cell
							class="quantity-cell"
						>
							{quantity(bin.quantity)}<span class="unit">
								{bin.quantity !== null ? 'units' : ''}
							</span>
						</Table.Cell><Table.Cell><Status value={bin.stock_status} /></Table.Cell><Table.Cell>
							<Status value={bin.freshness} />
						</Table.Cell><Table.Cell><Status value={bin.source} source /></Table.Cell><Table.Cell>
							<a href="/bins/{bin.id}" aria-label="View bin {bin.code}" class="row-link">
								<ArrowUpRight size={16} />
							</a>
						</Table.Cell>
					</Table.Row>{/each}
			</Table.Body>
		</Table.Root>{#if !overview.bins.length}<div class="empty-inline">
				No bins yet. <a href="/bins">Create your first bin.</a>
			</div>{/if}
	</section>
	<div class="recent-heading">
		<h2>Recent movements</h2>
		<a href="/movements">All movements <ArrowRight size={13} /></a>
	</div>
	<div class="recent-list">
		{#each overview.movements.slice(0, 4) as movement}<a
				href="/bins/{movement.bin_id}"
				class="recent-item"
			>
				<span class="movement-icon"><ArrowDownLeft size={17} /></span><span>
					<strong>{movement.product_name}</strong><small>
						{movement.bin_code} · {date(movement.occurred_at)}
					</small>
				</span><span class="movement-quantity">
					{movement.delta === null
						? 'Baseline'
						: movement.delta > 0
							? `+${movement.delta}`
							: movement.delta}<small>units</small>
				</span>
			</a>{/each}{#if !overview.movements.length}<div class="empty-inline">
				No recorded movements yet.
			</div>{/if}
	</div>
{:else}<Problem
		message={problem ?? 'No inventory data is available.'}
		retry={() => invalidateAll()}
	/>{/if}
