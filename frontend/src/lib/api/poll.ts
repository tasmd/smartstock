/** One request at a time. Hidden tabs pause; all timers/requests stop on cleanup. */
export function startPolling(run: (signal: AbortSignal) => Promise<void>, interval = 1000) {
	let stopped = false,
		active = false,
		failures = 0;
	let timer: ReturnType<typeof setTimeout> | undefined;
	let controller: AbortController | undefined;
	async function tick() {
		if (stopped || active || document.hidden) return;
		active = true;
		controller = new AbortController();
		try {
			await run(controller.signal);
			failures = 0;
		} catch {
			failures++;
		} finally {
			active = false;
			if (!stopped && !document.hidden)
				timer = setTimeout(tick, Math.min(30000, interval * 2 ** Math.min(failures, 5)));
		}
	}
	const visible = () => {
		clearTimeout(timer);
		if (document.hidden) controller?.abort();
		else void tick();
	};
	document.addEventListener('visibilitychange', visible);
	timer = setTimeout(tick, interval);
	return () => {
		stopped = true;
		clearTimeout(timer);
		controller?.abort();
		document.removeEventListener('visibilitychange', visible);
	};
}
