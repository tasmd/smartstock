export function quantity(value: number | null | undefined) {
	return value == null ? 'Unknown' : new Intl.NumberFormat('en').format(value);
}
export function mass(value: number | null | undefined) {
	return value == null
		? '—'
		: `${new Intl.NumberFormat('en', { maximumFractionDigits: 2 }).format(value)} g`;
}
export function date(value: string | null | undefined) {
	return value
		? new Intl.DateTimeFormat('en-GB', {
				day: '2-digit',
				month: 'short',
				hour: '2-digit',
				minute: '2-digit',
				timeZone: 'UTC'
			}).format(new Date(value)) + ' UTC'
		: 'Never received';
}
export function label(value: string) {
	return value.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase());
}
export function safeReturn(value: string | null) {
	return value &&
		value.startsWith('/') &&
		!value.startsWith('//') &&
		!value.includes('\\') &&
		!value.includes(':') &&
		!/[\r\n]/.test(value)
		? value
		: '/';
}
