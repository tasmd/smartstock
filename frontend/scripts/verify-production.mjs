import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import assert from 'node:assert/strict';
import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
const child = spawn(process.execPath, ['build/index.js'], {
	cwd: fileURLToPath(new URL('../', import.meta.url)),
	env: {
		...process.env,
		HOST: '127.0.0.1',
		PORT: '5183',
		ORIGIN: 'http://127.0.0.1:5183',
		SMARTSTOCK_PREVIEW: '1',
		SMARTSTOCK_API_ORIGIN: 'http://127.0.0.1:59999'
	},
	stdio: 'pipe'
});
let output = '';
child.stderr.on('data', (data) => (output += data));
child.stdout.on('data', (data) => (output += data));
try {
	let ready = false;
	for (let i = 0; i < 40; i++) {
		try {
			const response = await fetch('http://127.0.0.1:5183/login');
			if (response.ok) {
				ready = true;
				break;
			}
		} catch {}
		await delay(250);
	}
	assert(ready, output);
	const login = await (await fetch('http://127.0.0.1:5183/login')).text();
	assert(!login.includes('preview@smartstock.local'));
	assert(!login.includes('Open preview workspace'));
	const me = await fetch('http://127.0.0.1:5183/api/v1/me');
	assert.equal(me.status, 503);
	const payload = await me.json();
	assert.equal(payload.error.code, 'backend_unavailable');
	const previewLogin = await fetch('http://127.0.0.1:5183/api/v1/auth/login', {
		method: 'POST',
		headers: { Origin: 'http://127.0.0.1:5183', 'Content-Type': 'application/json' },
		body: JSON.stringify({ email: 'preview@smartstock.local', password: 'preview-only' })
	});
	assert.equal(previewLogin.status, 503);
	assert.equal(previewLogin.headers.get('set-cookie'), null);
	const mutation = await fetch('http://127.0.0.1:5183/api/v1/products', {
		method: 'POST',
		headers: { Origin: 'https://other.example', 'Content-Type': 'application/json' },
		body: '{}'
	});
	assert.equal(mutation.status, 403);
	console.log(
		'Production checks passed: preview flag ignored, no sample login, no fixture fallback, cross-origin mutation rejected.'
	);
} finally {
	child.kill();
}

const root = fileURLToPath(new URL('../build/server/', import.meta.url));
async function inspect(directory) {
	for (const entry of await readdir(directory, { withFileTypes: true })) {
		const target = path.join(directory, entry.name);
		if (entry.isDirectory()) await inspect(target);
		else if (entry.name.endsWith('.js') || entry.name.endsWith('.map')) {
			const source = await readFile(target, 'utf8');
			assert(
				!/Stainless steel bolts|SIM-SHELF-01|preview-fixture/.test(source),
				`Preview fixture data packaged in ${target}`
			);
		}
	}
}
await inspect(root);
console.log(
	'Production artifact check passed: preview fixture data is excluded from server bundles.'
);
