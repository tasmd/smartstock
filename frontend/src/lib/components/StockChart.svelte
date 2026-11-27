<script lang="ts">
	import type { Measurement } from '#lib/api/types.js';
	import { date } from '#lib/format.js';
	let {
		measurements,
		title = 'Quantity over time'
	}: { measurements: Measurement[]; title?: string } = $props();
	let samples = $derived(
		[...measurements].sort((a, b) => Date.parse(a.measured_at) - Date.parse(b.measured_at))
	);
	let max = $derived(Math.max(1, ...samples.map((p) => p.quantity ?? 0)));
	let segments = $derived.by(() => {
		if (!samples.length) return [];
		const start = Date.parse(samples[0].measured_at);
		const span = Math.max(1, Date.parse(samples[samples.length - 1].measured_at) - start);
		const paths: string[] = [];
		let current = '';
		samples.forEach((p) => {
			if (p.quantity === null) {
				if (current) paths.push(current);
				current = '';
				return;
			}
			const x = 36 + ((Date.parse(p.measured_at) - start) / span) * 600,
				y = 170 - (p.quantity / max) * 140;
			current += `${current ? ' L' : 'M'}${x},${y}`;
		});
		if (current) paths.push(current);
		return paths;
	});
</script>

{#if samples.some((p) => p.quantity !== null)}
	<div class="stock-chart">
		<svg
			viewBox="0 0 660 220"
			role="img"
			aria-label="{title}. {samples.length} recorded measurements, values in units."
		>
			{#each [0, 0.5, 1] as tick}<line
					x1="36"
					x2="636"
					y1={170 - tick * 140}
					y2={170 - tick * 140}
					class="chart-grid"
				/><text x="25" y={174 - tick * 140} text-anchor="end" class="chart-label">
					{Math.round(max * tick)}
				</text>{/each}
			{#each segments as path}<path
					d={path}
					fill="none"
					stroke="currentColor"
					stroke-width="2.5"
					stroke-linejoin="round"
				/>{/each}
			<text x="36" y="200" class="chart-label">
				{date(samples[0]?.measured_at).slice(7, 13)}
			</text><text x="636" y="200" text-anchor="end" class="chart-label">
				{date(samples.at(-1)?.measured_at).slice(7, 13)} UTC
			</text>
		</svg>
	</div>
	<details class="chart-data">
		<summary>View recorded values</summary>
		<div class="table-scroll">
			<table>
				<caption class="sr-only">{title} data</caption><thead>
					<tr>
						<th>Measured at (UTC)</th><th>Quantity (units)</th><th>Net mass (g)</th><th>Source</th>
					</tr>
				</thead><tbody>
					{#each samples as sample}<tr>
							<td>{date(sample.measured_at)}</td><td>{sample.quantity ?? 'Unknown'}</td><td>
								{sample.net_weight_g ?? 'Unknown'}
							</td><td>{sample.source}</td>
						</tr>{/each}
				</tbody>
			</table>
		</div>
	</details>
{:else}<div class="empty-chart">
		No recorded measurements in this period.<span>
			History will appear after the first accepted reading.
		</span>
	</div>{/if}
