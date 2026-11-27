<script lang="ts">
	import { WifiOff, RefreshCw } from '@lucide/svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	let { message, retry }: { message: string; retry?: () => void } = $props();
</script>

<div class="problem-panel" role="alert">
	<WifiOff size={24} />
	<h2>We couldn't load this view</h2>
	<p>{message}</p>
	{#if retry}<Button variant="outline" onclick={retry}>
			<RefreshCw size={14} /> Try again
		</Button>{/if}
</div>
