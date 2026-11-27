<script lang="ts">
	import { page } from '$app/state';
	import { Button } from '#lib/components/ui/button/index.js';
</script>

<main class="error-page">
	<span class="eyebrow">SMARTSTOCK</span>
	<h1>{page.status === 404 ? 'Page not found' : 'This view could not be loaded'}</h1>
	<p>
		{page.status === 404
			? 'Check the address or return to your workspace.'
			: 'Try again in a moment. Your stored inventory has not been reset.'}
	</p>
	<Button href="/">Return to overview</Button>
</main>
