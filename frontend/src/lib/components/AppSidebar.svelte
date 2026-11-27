<script lang="ts">
	import { page } from '$app/state';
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
		LogOut
	} from '@lucide/svelte';
	import * as Sidebar from '#lib/components/ui/sidebar/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { Session } from '#lib/api/types.js';
	let {
		data,
		onLogout
	}: { data: { preview: boolean; session: Session | null }; onLogout: () => void } = $props();
	const sidebar = Sidebar.useSidebar();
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

	const current = $derived(page.url.pathname.startsWith('/settings') ? 'Settings' : '');
</script>

<Sidebar.Root collapsible="icon" class="app-sidebar">
	<Sidebar.Header class="p-5 pb-4">
		<a href="/" class="brand">
			<span class="brand-mark"><Box size={20} strokeWidth={1.8} /></span><span class="brand-name">
				SmartStock<span>INVENTORY WORKSPACE</span>
			</span>
		</a>
	</Sidebar.Header>
	<Sidebar.Content>
		<div class="workspace-switch">
			<span class="workspace-avatar">S</span><span>
				SmartStock Lab<small>{data.preview ? 'Preview workspace' : 'Stock operations'}</small>
			</span><ChevronDown size={14} />
		</div>
		{#each groups as group}<Sidebar.Group>
				<Sidebar.GroupLabel>{group.label}</Sidebar.GroupLabel><Sidebar.Menu>
					{#each group.items as item}<Sidebar.MenuItem>
							<Sidebar.MenuButton
								isActive={item.href === '/'
									? page.url.pathname === '/'
									: page.url.pathname.startsWith(item.href)}
								tooltipContent={item.title}
							>
								{#snippet child({ props })}<a
										{...props}
										href={item.href}
										onclick={() => sidebar.setOpenMobile(false)}
										aria-current={(
											item.href === '/'
												? page.url.pathname === '/'
												: page.url.pathname.startsWith(item.href)
										)
											? 'page'
											: undefined}
									>
										<item.icon /><span>{item.title}</span>
									</a>{/snippet}
							</Sidebar.MenuButton>
						</Sidebar.MenuItem>{/each}
				</Sidebar.Menu>
			</Sidebar.Group>{/each}
		<Sidebar.Group class="mt-auto">
			<Sidebar.Menu>
				<Sidebar.MenuItem>
					<Sidebar.MenuButton isActive={current === 'Settings'} tooltipContent="Settings">
						{#snippet child({ props })}<a
								{...props}
								href="/settings"
								onclick={() => sidebar.setOpenMobile(false)}
							>
								<Settings /><span>Settings</span>
							</a>{/snippet}
					</Sidebar.MenuButton>
				</Sidebar.MenuItem>
			</Sidebar.Menu>
		</Sidebar.Group>
	</Sidebar.Content><Sidebar.Footer class="border-t p-4">
		<div class="account-row">
			<a href="/settings" onclick={() => sidebar.setOpenMobile(false)} class="account-link">
				<span class="account-avatar">
					{data.session?.user.name
						.split(' ')
						.map((n) => n[0])
						.slice(0, 2)
						.join('') ?? 'SS'}
				</span><span class="account-name">
					{data.session?.user.name ?? 'Workspace access'}<small>
						{data.session?.user.role ?? 'Not connected'}
					</small>
				</span>
			</a>{#if data.session}<Button
					size="icon-sm"
					variant="ghost"
					aria-label="Sign out"
					onclick={onLogout}
				>
					<LogOut size={15} />
				</Button>{/if}
		</div>
	</Sidebar.Footer><Sidebar.Rail />
</Sidebar.Root>
