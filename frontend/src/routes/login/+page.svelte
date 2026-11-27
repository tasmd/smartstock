<script lang="ts">
	import { goto, invalidateAll } from '$app/navigation';
	import { page } from '$app/state';
	import { onMount, untrack } from 'svelte';
	import { Box, ArrowRight, FlaskConical } from '@lucide/svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Label } from '#lib/components/ui/label/index.js';
	import { request, ApiError } from '#lib/api/client.js';
	import { safeReturn } from '#lib/format.js';
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();
	let email = $state(untrack(() => (data.preview ? 'preview@smartstock.local' : ''))),
		password = $state(untrack(() => (data.preview ? 'preview-only' : ''))),
		problem = $state(''),
		pending = $state(false);
	let ready = $state(false);
	onMount(() => {
		ready = true;
	});

	async function login(event: SubmitEvent) {
		event.preventDefault();
		if (pending) return;
		pending = true;
		problem = '';
		try {
			await request('/auth/login', { method: 'POST', body: { email, password } });
			await goto(safeReturn(page.url.searchParams.get('returnTo')));
			await invalidateAll();
		} catch (e) {
			problem = e instanceof ApiError ? e.message : 'Could not connect to the stock service.';
		} finally {
			pending = false;
		}
	}
</script>

<svelte:head><title>Sign in · SmartStock</title></svelte:head>
<div class="login-page">
	<a class="brand login-brand" href="/">
		<span class="brand-mark"><Box size={22} /></span><span class="brand-name">SmartStock</span>
	</a>
	<section class="login-card">
		<span class="eyebrow">YOUR INVENTORY WORKSPACE</span>
		<h1>Welcome back.</h1>
		<p>Sign in to keep your stock in sight.</p>
		{#if data.preview}<div class="login-preview">
				<FlaskConical size={17} />
				<div>
					<strong>Development preview</strong><span>
						The credentials below open sample data only. No live sensors or persistent stock.
					</span>
				</div>
			</div>{/if}
		<form onsubmit={login} class="resource-form">
			<div class="form-field">
				<Label for="email">Email address</Label><Input
					id="email"
					type="email"
					autocomplete="username"
					bind:value={email}
					placeholder="you@example.com"
					required
				/>
			</div>
			<div class="form-field">
				<Label for="password">Password</Label><Input
					id="password"
					type="password"
					autocomplete="current-password"
					bind:value={password}
					required
				/>
			</div>
			{#if data.preview}<p class="field-help">
					Preview credentials: preview@smartstock.local / preview-only
				</p>{/if}{#if problem}<p class="form-error" role="alert">{problem}</p>{/if}<Button
				type="submit"
				class="w-full"
				disabled={pending || !ready}
			>
				{pending ? 'Signing in…' : data.preview ? 'Open preview workspace' : 'Sign in'}<ArrowRight
					size={15}
				/>
			</Button>
		</form>
		<p class="login-help">Workspace access is managed by your administrator.</p>
	</section>
	<p class="login-footer">Connected inventory. Clear decisions.</p>
</div>
