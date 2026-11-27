<script lang="ts">
	import { page, navigating } from '$app/state';
	import AppSidebar from '#lib/components/AppSidebar.svelte';
	import { goto, invalidateAll } from '$app/navigation';
	import { onMount, setContext, untrack } from 'svelte';
	import {
		LayoutDashboard,
		Package,
		Boxes,
		MapPin,
		Radio,
		ArrowUpDown,
		History,
		Bell,
		Settings,
		Box,
		ChevronDown,
		Sun,
		Moon,
		LogOut,
		FlaskConical,
		ArrowUpRight
	} from '@lucide/svelte';
	import * as Sidebar from '#lib/components/ui/sidebar/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { request } from '#lib/api/client.js';
	import type { LayoutProps } from './$types';
	let { data, children }: LayoutProps = $props();
	const connection = $state(untrack(() => ({ ok: !!data.session })));
	setContext('smartstock-api', connection);
	$effect(() => {
		connection.ok = !!data.session;
	});
	let dark = $state(false),
		error = $state('');
	const groups = [
		{
			label: 'Workspace',
			items: [
				{ title: 'Overview', href: '/', icon: LayoutDashboard },
				{ title: 'Inventory', href: '/inventory', icon: Boxes },
				{ title: 'Products', href: '/products', icon: Package },
				{ title: 'Locations', href: '/locations', icon: MapPin },
				{ title: 'Bins', href: '/bins', icon: Box }
			]
		},
		{
			label: 'Monitoring',
			items: [
				{ title: 'Devices', href: '/devices', icon: Radio },
				{ title: 'Movements', href: '/movements', icon: ArrowUpDown },
				{ title: 'History', href: '/history', icon: History },
				{ title: 'Alerts', href: '/alerts', icon: Bell }
			]
		}
	];
	const current = $derived(
		groups
			.flatMap((g) => g.items)
			.find((i) =>
				i.href === '/' ? page.url.pathname === '/' : page.url.pathname.startsWith(i.href)
			)?.title ?? 'Settings'
	);
	onMount(() => {
		dark = document.documentElement.classList.contains('dark');
	});
	function theme() {
		dark = !dark;
		document.documentElement.classList.toggle('dark', dark);
		try {
			localStorage.setItem('smartstock-theme', dark ? 'dark' : 'light');
		} catch {
			/* preference storage is optional */
		}
	}
	async function logout() {
		try {
			await request('/auth/logout', { method: 'POST', csrf: data.session?.csrf_token });
			await goto('/login');
			await invalidateAll();
		} catch (e) {
			error = e instanceof Error ? e.message : 'Could not sign out.';
		}
	}
</script>

<svelte:head>
	<title>{current} · SmartStock</title><meta
		name="description"
		content="Inventory, connected bins and measurement history in one workspace."
	/>
</svelte:head>
<a href="#main" class="skip-link">Skip to content</a>
<Sidebar.Provider style="--sidebar-width: 15rem;">
	<AppSidebar {data} onLogout={logout} />
	<Sidebar.Inset class="min-w-0">
		<header class="app-header">
			<div class="header-crumb">
				<Sidebar.Trigger /><span class="crumb-divider"></span><span class="muted">
					Workspace
				</span><span class="muted">/</span><span>{current}</span>
			</div>
			<div class="header-tools">
				<span class="connection-label">
					<span class="status-dot"></span>{data.preview
						? connection.ok
							? 'Preview snapshot'
							: 'Preview offline'
						: connection.ok
							? 'API connected'
							: 'Service unavailable'}
				</span><Button
					variant="ghost"
					size="icon-sm"
					aria-label={dark ? 'Use light theme' : 'Use dark theme'}
					onclick={theme}
				>
					{#if dark}<Sun size={17} />{:else}<Moon size={17} />{/if}
				</Button><Button variant="ghost" size="icon-sm" href="/alerts" aria-label="Open alerts">
					<Bell size={17} />
				</Button>
			</div>
		</header>
		{#if data.preview}<div class="preview-banner">
				<FlaskConical size={14} /><strong>Preview workspace</strong><span>
					Sample data. Changes reset when the preview restarts.
				</span>
			</div>{/if}
		{#if error}<div class="inline-error" role="alert">{error}</div>{/if}
		{#if navigating.to}<div class="navigation-progress" role="status">
				<span class="sr-only">Loading view…</span>
			</div>{/if}
		<div id="main" class="app-main" aria-busy={!!navigating.to}>{@render children()}</div>
		<footer class="app-footer">
			<span>SmartStock <span class="muted">/ Connected inventory</span></span><span>
				{data.preview
					? 'Development preview · No live sensors'
					: 'Your workspace, in view.'}<ArrowUpRight size={12} />
			</span>
		</footer>
	</Sidebar.Inset>
</Sidebar.Provider>
