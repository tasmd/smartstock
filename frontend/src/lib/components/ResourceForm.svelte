<script lang="ts">
	import * as Dialog from '#lib/components/ui/dialog/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Label } from '#lib/components/ui/label/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import * as Select from '#lib/components/ui/native-select/index.js';
	import { ApiError, request } from '#lib/api/client.js';
	import { schemas, type FormKind } from '#lib/api/validation.js';
	import type { Session } from '#lib/api/types.js';
	type Option = { value: string; label: string };
	type Field = {
		key: string;
		label: string;
		type?: string;
		help?: string;
		options?: Option[];
		default?: string | number;
		min?: number;
		step?: string;
	};
	let {
		open = $bindable(false),
		kind,
		title,
		endpoint,
		session,
		initial = {},
		options = {},
		revision,
		onSaved
	}: {
		open: boolean;
		kind: FormKind;
		title: string;
		endpoint: string;
		session: Session | null;
		initial?: Record<string, unknown>;
		options?: Record<string, Option[]>;
		revision?: number;
		onSaved: () => void;
	} = $props();
	let values = $state<Record<string, string | number>>({}),
		errors = $state<Record<string, string>>({}),
		problem = $state(''),
		pending = $state(false);
	const fields: Field[] = $derived.by(() => {
		const text = (key: string, label: string): Field => ({ key, label });
		if (kind === 'products')
			return [
				text('name', 'Product name'),
				text('sku', 'SKU'),
				text('category', 'Category'),
				{
					key: 'unit_mass_g',
					label: 'Unit mass (g)',
					type: 'number',
					min: 0.0001,
					step: 'any',
					help: 'Nominal mass of one homogeneous item.'
				},
				{ key: 'minimum', label: 'Minimum stock (units)', type: 'number', min: 0, default: 3 },
				{ key: 'description', label: 'Description', type: 'textarea' }
			] satisfies Field[];
		if (kind === 'locations')
			return [
				text('name', 'Location name'),
				text('code', 'Location code'),
				{ key: 'description', label: 'Description', type: 'textarea' }
			] satisfies Field[];
		if (kind === 'bins')
			return [
				text('name', 'Bin name'),
				text('code', 'Bin code'),
				{ key: 'location_id', label: 'Location', options: options.locations ?? [] },
				{
					key: 'capacity_g',
					label: 'Gross sensor capacity (g)',
					type: 'number',
					min: 1,
					step: 'any',
					help: 'Includes the container. Leave stock unassigned until configuration.',
					default: 5000
				}
			] satisfies Field[];
		if (kind === 'devices')
			return [
				text('label', 'Device label'),
				text('external_id', 'External device ID'),
				{
					key: 'source',
					label: 'Source',
					default: 'simulator',
					options: [
						{ value: 'simulator', label: 'Simulator' },
						{ value: 'hardware', label: 'Hardware' }
					]
				},
				{
					key: 'sensor_type',
					label: 'Sensor type',
					default: 'simulated',
					options: [
						{ value: 'simulated', label: 'Simulated' },
						{ value: 'hx711', label: 'Load cell / HX711' },
						{ value: 'fsr', label: 'FSR' },
						{ value: 'other', label: 'Other / unconfirmed' }
					]
				},
				{
					key: 'expected_interval_s',
					label: 'Expected reporting interval (s)',
					type: 'number',
					min: 0.1,
					step: 'any',
					default: 1,
					help: 'Used to evaluate stale and offline status.'
				}
			] satisfies Field[];
		return [
			{ key: 'product_id', label: 'Product', options: options.products ?? [] },
			{ key: 'device_id', label: 'Device', options: options.devices ?? [] },
			{
				key: 'tare_g',
				label: 'Empty container tare (g)',
				type: 'number',
				min: 0,
				step: 'any',
				default: 0
			},
			{ key: 'minimum', label: 'Minimum stock (units)', type: 'number', min: 0, default: 3 },
			{
				key: 'reason',
				label: 'Reason for configuration',
				type: 'textarea',
				help: 'Creates a new baseline. This does not send a physical tare command.'
			}
		] satisfies Field[];
	});
	$effect(() => {
		if (open) {
			const next: Record<string, string | number> = {};
			for (const field of fields)
				next[field.key] = String(initial[field.key] ?? field.default ?? '');
			values = next;
			errors = {};
			problem = '';
		}
	});
	async function submit(event: SubmitEvent) {
		event.preventDefault();
		if (pending || !session) return;
		errors = {};
		problem = '';
		const body: Record<string, unknown> = {};
		for (const field of fields)
			body[field.key] =
				field.type === 'number' ? Number(values[field.key]) : (values[field.key] ?? '');
		if (kind === 'assignment') body.expected_revision = initial.expected_revision;
		const result = schemas[kind].safeParse(body);
		if (!result.success) {
			errors = Object.fromEntries(result.error.issues.map((x) => [String(x.path[0]), x.message]));
			return;
		}
		pending = true;
		try {
			await request(endpoint, {
				method: revision !== undefined && kind === 'products' ? 'PATCH' : 'POST',
				body: result.data,
				csrf: session.csrf_token,
				revision
			});
			open = false;
			onSaved();
		} catch (error) {
			problem = error instanceof Error ? error.message : 'Unable to save.';
			if (error instanceof ApiError) errors = error.fields;
		} finally {
			pending = false;
		}
	}
</script>

<Dialog.Root bind:open>
	<Dialog.Content class="max-h-[90svh] overflow-y-auto sm:max-w-lg">
		<Dialog.Header>
			<Dialog.Title>{title}</Dialog.Title><Dialog.Description>
				{kind === 'assignment'
					? 'Changing assignment clears the current estimate until a new stable baseline is accepted.'
					: 'Save these details to your current workspace.'}
			</Dialog.Description>
		</Dialog.Header>
		<form onsubmit={submit} class="resource-form">
			{#each fields as field}<div class="form-field">
					<Label for="form-{field.key}">{field.label}</Label>{#if field.options}<Select.Root
							id="form-{field.key}"
							bind:value={values[field.key]}
							required
							aria-invalid={!!errors[field.key]}
						>
							<Select.Option value="">
								Choose an option
							</Select.Option>{#each field.options as option}<Select.Option value={option.value}>
									{option.label}
								</Select.Option>{/each}
						</Select.Root>{:else if field.type === 'textarea'}<Textarea
							id="form-{field.key}"
							bind:value={values[field.key]}
							required={field.key === 'reason'}
							aria-invalid={!!errors[field.key]}
						/>{:else}<Input
							id="form-{field.key}"
							type={field.type === 'number' ? 'number' : 'text'}
							bind:value={values[field.key]}
							min={field.min}
							step={field.step ?? '1'}
							required={!['category', 'description'].includes(field.key)}
							aria-invalid={!!errors[field.key]}
						/>{/if}{#if errors[field.key]}<p class="field-error" role="alert">
							{errors[field.key]}
						</p>{:else if field.help}<p class="field-help">{field.help}</p>{/if}
				</div>{/each}
			{#if problem}<p class="form-error" role="alert">{problem}</p>{/if}<Dialog.Footer>
				<Button variant="outline" onclick={() => (open = false)} disabled={pending}>
					Cancel
				</Button><Button type="submit" disabled={pending || !session}>
					{pending ? 'Saving…' : 'Save changes'}
				</Button>
			</Dialog.Footer>
		</form>
	</Dialog.Content>
</Dialog.Root>
