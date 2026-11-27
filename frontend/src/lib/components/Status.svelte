<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { label } from '#lib/format.js';
	let { value, source = false }: { value: string | null; source?: boolean } = $props();
	let tone = $derived(
		['low', 'warning', 'stale', 'uncalibrated', 'pending'].includes(value ?? '')
			? 'warn'
			: ['out', 'critical', 'offline', 'sensor_error', 'fault', 'failed'].includes(value ?? '')
				? 'danger'
				: ['normal', 'online', 'current', 'valid', 'verified', 'resolved'].includes(value ?? '')
					? 'good'
					: 'neutral'
	);
</script>

<Badge variant="outline" class="status-badge {tone} {source ? 'source-badge' : ''}">
	<span class="status-dot" aria-hidden="true"></span>{value ? label(value) : 'Unassigned'}
</Badge>
