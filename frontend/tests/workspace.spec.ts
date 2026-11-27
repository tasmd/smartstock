import { test, expect } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

test.beforeEach(async ({ page }) => {
	await page.goto('/login');
	await page.getByRole('button', { name: 'Open preview workspace' }).click();
	await expect(page.getByRole('heading', { name: 'Every item. In view.' })).toBeVisible();
});

test('desktop overview, responsive navigation and both themes', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 1050 });
	await expect(
		page.getByText('Sample data. Changes reset when the preview restarts.')
	).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Inventory at a glance' })).toBeVisible();
	await mkdir('../docs/evidence/screenshots', { recursive: true });
	await page.screenshot({
		path: '../docs/evidence/screenshots/overview-desktop.png',
		fullPage: true
	});
	await page.getByRole('button', { name: 'Use dark theme' }).click();
	await expect(page.locator('html')).toHaveClass(/dark/);
	await page.reload();
	await expect(page.locator('html')).toHaveClass(/dark/);
	await page.screenshot({ path: '../docs/evidence/screenshots/overview-dark.png', fullPage: true });
	await page.getByRole('button', { name: 'Use light theme' }).click();
	await page.setViewportSize({ width: 390, height: 844 });
	await expect
		.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
		.toBeTruthy();
	await page.screenshot({
		path: '../docs/evidence/screenshots/overview-mobile.png',
		fullPage: true
	});
	await page.getByRole('button', { name: 'Toggle Sidebar' }).first().click();
	await page.getByRole('link', { name: 'Inventory', exact: true }).click();
	await expect(page.getByRole('heading', { name: 'Inventory', exact: true })).toBeVisible();
});

test('all principal routes have useful views, and invalid routes return 404', async ({ page }) => {
	for (const [path, title] of [
		['/inventory', 'Inventory'],
		['/products', 'Products'],
		['/locations', 'Locations'],
		['/bins', 'Bins'],
		['/devices', 'Devices'],
		['/movements', 'Movements'],
		['/alerts', 'Alerts'],
		['/history', 'Measurement history'],
		['/settings', 'Settings']
	]) {
		await page.goto(path);
		await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
		await expect(page.getByText("We couldn't load this view")).toHaveCount(0);
	}
	const response = await page.goto('/does-not-exist');
	expect(response?.status()).toBe(404);
	await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible();
});

test('product creation, editing, archive, duplicate validation and empty search', async ({
	page
}) => {
	await page.goto('/products');
	await page.getByRole('button', { name: 'Add product', exact: true }).first().click();
	const dialog = page.getByRole('dialog');
	await expect(dialog).toBeVisible();
	await dialog.getByLabel('Product name').fill('Browser test reference piece');
	await dialog.getByLabel('SKU', { exact: true }).fill('BROWSER-50G');
	await dialog.getByLabel('Unit mass (g)').fill('0');
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(dialog).toBeVisible();
	await dialog.getByLabel('Unit mass (g)').fill('50');
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(dialog).toBeHidden();
	const row = page.getByRole('row').filter({ hasText: 'Browser test reference piece' });
	await expect(row).toContainText('Unknown');
	await expect(row).toContainText('Unassigned');
	await page.getByRole('link', { name: 'Browser test reference piece', exact: true }).click();
	await page.getByRole('button', { name: 'Edit product' }).click();
	await dialog.getByLabel('Product name').fill('Edited browser test piece');
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(page.getByRole('heading', { name: 'Edited browser test piece' })).toBeVisible();
	await page.getByRole('button', { name: 'Archive', exact: true }).click();
	await page.getByRole('dialog').getByRole('button', { name: 'Archive product' }).click();
	await expect(page).toHaveURL(/\/products$/);
	await page.getByRole('button', { name: 'Add product', exact: true }).first().click();
	await dialog.getByLabel('Product name').fill('Duplicate');
	await dialog.getByLabel('SKU', { exact: true }).fill('BOLT-M8');
	await dialog.getByLabel('Unit mass (g)').fill('50');
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(dialog.getByText('Choose a unique SKU.')).toBeVisible();
	await dialog.getByRole('button', { name: 'Cancel', exact: true }).click();
	await page.getByRole('searchbox', { name: 'Search Products' }).fill('NO-MATCH-XYZ');
	await page.getByRole('button', { name: 'Apply', exact: true }).click();
	await expect(page.getByRole('heading', { name: 'No products to show' })).toBeVisible();
});

test('zero, unknown and last-known quantities stay distinct; alert ack remains active', async ({
	page
}) => {
	await page.goto('/inventory');
	await expect(page.getByRole('row').filter({ hasText: 'Copper fittings' })).toContainText('0');
	await expect(page.getByRole('row').filter({ hasText: 'Brass nuts' })).toContainText('Unknown');
	await expect(page.getByRole('row').filter({ hasText: 'Cable ties' })).toContainText('75');
	await expect(page.getByRole('row').filter({ hasText: 'Cable ties' })).toContainText('Offline');
	await page.goto('/alerts');
	const row = page.getByRole('row').filter({ hasText: 'Bolts are running low' });
	await row.getByRole('button', { name: 'Acknowledge' }).click();
	await expect(row).toContainText('Alex Morgan');
	await expect(row).toContainText('Active');
	await page.goto('/bins/bin-1');
	await expect(page.getByRole('heading', { name: 'Bin A-01' })).toBeVisible();
	await expect(page.getByText('Quantity history', { exact: true })).toBeVisible();
	await page.screenshot({ path: '../docs/evidence/screenshots/bin-detail.png', fullPage: true });
});

test('registering a device does not invent calibration or stock', async ({ page }) => {
	await page.goto('/devices');
	await page.getByRole('button', { name: 'Register device', exact: true }).click();
	const dialog = page.getByRole('dialog');
	await dialog.getByLabel('Device label').fill('Browser test simulator');
	await dialog.getByLabel('External device ID').fill('BROWSER-SIM-01');
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(dialog).toBeHidden();
	const row = page.getByRole('row').filter({ hasText: 'Browser test simulator' });
	await expect(row).toContainText('Never seen');
	await expect(row).toContainText('Uncalibrated');
});

test('sign out revokes preview session and protects the workspace', async ({ page }) => {
	await page.getByRole('button', { name: 'Sign out' }).click();
	await expect(page.getByRole('heading', { name: 'Welcome back.' })).toBeVisible();
	await page.goto('/products');
	await expect(page).toHaveURL(/\/login$/);
});

test('create location and bin without inventing measured stock', async ({ page }) => {
	await page.goto('/locations');
	await page.getByRole('button', { name: 'Add location', exact: true }).click();
	let dialog = page.getByRole('dialog');
	await dialog.getByLabel('Location name').fill('Browser test location');
	await dialog.getByLabel('Location code').fill('E2E-LOC');
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(dialog).toBeHidden();
	await page.goto('/bins');
	await page.getByRole('button', { name: 'Add bin', exact: true }).click();
	dialog = page.getByRole('dialog');
	await dialog.getByLabel('Bin name').fill('Browser test empty bin');
	await dialog.getByLabel('Bin code').fill('E2E-BIN');
	await dialog
		.getByLabel('Location', { exact: true })
		.selectOption({ label: 'Browser test location' });
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(dialog).toBeHidden();
	const row = page.getByRole('row').filter({ hasText: 'E2E-BIN' });
	await expect(row).toContainText('Unknown');
	await expect(row).toContainText('Unassigned');
});

test('configuring a bin requires a fresh baseline instead of a fake stock movement', async ({
	page
}) => {
	const before = await (await page.request.get('/api/v1/movements?bin_id=bin-2')).json();
	await page.goto('/bins/bin-2');
	await page.getByRole('button', { name: 'Configure assignment' }).click();
	const dialog = page.getByRole('dialog');
	await dialog
		.getByLabel('Reason for configuration')
		.fill('Verification after replacing container');
	await dialog.getByLabel('Empty container tare (g)').fill('120');
	await dialog.getByRole('button', { name: 'Save changes' }).click();
	await expect(dialog).toBeHidden();
	await expect(page.locator('.primary-quantity')).toContainText('Unknown');
	const after = await (await page.request.get('/api/v1/movements?bin_id=bin-2')).json();
	expect(after.total).toBe(before.total);
});

test('API interruption keeps last known data and recovers without fake zeros', async ({ page }) => {
	await page.route('**/api/v1/dashboard/overview', (route) =>
		route.fulfill({
			status: 503,
			contentType: 'application/json',
			body: JSON.stringify({
				error: {
					code: 'outage',
					message: 'Test service outage',
					field_errors: {},
					request_id: 'test-outage'
				}
			})
		})
	);
	await expect(page.getByRole('alert')).toContainText('Test service outage');
	await expect(page.getByText('Preview offline', { exact: true })).toBeVisible();
	await expect(page.getByRole('row').filter({ hasText: 'Cable ties' })).toContainText('75');
	await page.unroute('**/api/v1/dashboard/overview');
	await expect(page.getByText('Preview snapshot', { exact: true })).toBeVisible({ timeout: 10000 });
	await expect(page.getByText('Test service outage')).toHaveCount(0);
});
