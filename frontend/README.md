# SmartStock frontend

SvelteKit 3 / Svelte 5 / TypeScript 6 / Tailwind 4 / official shadcn-svelte Vega, neutral base with black primary. Node **26.13.1 LTS**, pnpm **12.23.0**. All direct packages are exact pins; `pnpm-lock.yaml` locks the transitive graph. TypeScript 7 is incompatible with SvelteKit's JavaScript compiler API, so 6.0.3 is the newest compatible stable version.

## Start without PostgreSQL or MQTT

On this Windows checkout the verified portable toolchain is already present under ignored `.tools/`. From repository root:

```powershell
.\scripts\frontend.ps1 dev:preview
```

Or, with the pinned Node/pnpm available in your terminal:

```sh
cd frontend
pnpm install --frozen-lockfile
pnpm dev:preview
```

Open http://127.0.0.1:5173/login and use the explicitly displayed preview credentials. Preview runs only in Vite development with `SMARTSTOCK_PREVIEW=1`, uses a separate in-memory preview session cookie and sample data, and resets all changes on server restart. It does not publish MQTT, persist stock or validate physical measurements. The visible banner always identifies it. Production ignores the flag and cannot access the preview handler.

## Normal API mode

`pnpm dev` uses the actual API, with no fixture fallback. `SMARTSTOCK_API_ORIGIN` defaults to http://127.0.0.1:9000; set another private HTTP(S) origin in `frontend/.env` if needed. The frontend proxies `/api/v1/*` and validates Origin for mutations. Backend must implement the [proposed contract](../docs/backend-contract.md), session cookie, CSRF, authorization and durable business rules. The current backend does not have these routes yet; normal mode truthfully shows unavailable/capability errors. No real dashboard login works until that backend contract is implemented.

```sh
pnpm types:api          # regenerate DTOs from ../contracts/api-v1.openapi.json
pnpm check             # strict Svelte/TypeScript
pnpm test              # isolated transport/validation/preview tests
pnpm test:e2e          # browser flows; system Chrome, isolated dev preview server
pnpm format:check
pnpm build             # adapter-node production output
node scripts/verify-production.mjs
```

Stop any running dev server before `pnpm test:e2e`: Vite permits one dev process per project. The suite starts its own fresh preview on port 5174 and stops it afterward. Playwright uses installed Google Chrome rather than downloading an unpinned browser. Production verification starts and stops a loopback-only build on port 5183 with the preview flag deliberately set, and verifies that no preview access/fallback occurs. No live DB/broker is needed for these checks. Browser tests validate frontend behavior against the contract adapter, not the later real backend.

Official scaffold: `sv@1.7.1 create --template minimal --types ts --add tailwindcss=plugins:none sveltekit-adapter=adapter:node --no-install frontend`. Official component initialization: `shadcn-svelte@1.8.2 init --base-color neutral` with Vega (classic) selected and explicit #lib aliases. `components.json` and generated CSS are the theme evidence; Mist is not used. Inter is locally bundled through Fontsource, no font CDN request at runtime.

Production builds resolve the preview-handler import to a fixture-free disabled module. The production verification script checks both runtime access and absence of fixture data in server bundles/maps.


Backend routes are now authored against this contract. Use [backend setup](../docs/backend-setup.md) to configure services and a real account before normal mode. Live service/browser integration checks remain unrun; preview/browser evidence above remains isolated frontend evidence.
