import { defineConfig } from '@playwright/test';
export default defineConfig({
	testDir: 'tests',
	fullyParallel: false,
	workers: 1,
	retries: 0,
	reporter: 'list',
	use: {
		baseURL: 'http://127.0.0.1:5174',
		channel: 'chrome',
		trace: 'retain-on-failure',
		screenshot: 'only-on-failure'
	},
	webServer: {
		command: 'node scripts/dev-preview.mjs --port 5174 --strictPort',
		url: 'http://127.0.0.1:5174/login',
		reuseExistingServer: false,
		timeout: 90000
	}
});
