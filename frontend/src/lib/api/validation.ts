import { z } from 'zod';
const name = z.string().trim().min(1, 'Enter a name.').max(160);
const code = z.string().trim().min(1, 'Enter a code.').max(64);
export const productSchema = z
	.object({
		sku: code,
		name,
		category: z.string().max(80).default(''),
		description: z.string().max(2000).default(''),
		unit_mass_g: z.number().positive('Unit mass must be positive.').max(1000000),
		minimum: z.number().int().min(0).max(1000000000)
	})
	.strict();
export const locationSchema = z
	.object({ code, name, description: z.string().max(1000).default('') })
	.strict();
export const binSchema = z
	.object({
		code,
		name,
		location_id: z.string().min(1, 'Choose a location.'),
		capacity_g: z.number().positive().max(1000000000)
	})
	.strict();
export const deviceSchema = z
	.object({
		external_id: code.regex(/^[A-Za-z0-9_-]+$/),
		label: name,
		source: z.enum(['hardware', 'simulator']),
		sensor_type: z.enum(['hx711', 'fsr', 'simulated', 'other']),
		expected_interval_s: z.number().min(0.1).max(3600)
	})
	.strict();
export const assignmentSchema = z
	.object({
		expected_revision: z.number().int().positive(),
		product_id: z.string().min(1),
		device_id: z.string().min(1),
		tare_g: z.number().min(0).max(1000000000),
		minimum: z.number().int().min(0).max(1000000000),
		reason: z.string().trim().min(3, 'Explain why the configuration is changing.').max(500)
	})
	.strict();
export const schemas = {
	products: productSchema,
	locations: locationSchema,
	bins: binSchema,
	devices: deviceSchema,
	assignment: assignmentSchema
};
export type FormKind = keyof typeof schemas;
