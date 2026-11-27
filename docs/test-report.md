# Test report - 2026-11-27

## Current backend authoring checkpoint

User requested backend implementation **without integration checks**. No PostgreSQL/Mosquitto/Docker processes, migrations against a server, MQTT publications or live frontend/backend browser flows were run. Earlier frontend preview evidence remains unchanged and separate. Sections below record earlier chronological checkpoints.

Current `.venv` Python suite: **193 passed**. This includes the previous 108 cases, nine password/configuration/evidence tests, 41 handler/query/revision tests, 19 ingest/worker cases, 15 repository/migration/ACL cases and the integer-overflow regression. HTTP handlers use fake connections; transactional service tests use in-memory doubles, not SQLite or a substitute database. They check control flow, not PostgreSQL lock/constraint/durability behavior.

Covered: salted password hashes, source-matched calibration evidence, origin/CSRF/session rotation/logout, expired sessions, rate-limit control flow, roles, workspace-scoped lookup parameters, structured errors, commit failure before success response, query/date/revision guards; migration checksum/apply-once behavior; SQL and PL/pgSQL parsing; assignment snapshots/no fake movement; stable baseline/deltas, duplicate/late/retired boot handling, invalid readings retaining stock, low/out/recovery lifecycle, rollback on injected ledger failure and no MQTT acknowledgement on storage failure. Parsing cannot validate foreign-key targets or runtime SQL against a server.

Commands: `python -m pytest -q`, `python -m ruff check backend/app tests/unit`, `python -m ruff format --check backend/app tests/unit`, `python -m pip check`. Hashed installation updated the previously clean `.venv-verify` with Psycopg 3.3.9, its binary wheel, tzdata and pglast 8.9; this is a verified locked update, not a new clean Linux install. Container tags/digests were queried from the official registry but images were not pulled or executed. Setup and deferred checks are in [backend-setup.md](backend-setup.md).

No PRD service/security/hardware acceptance gate is marked passed by isolated results. Current source includes v1 routes and persistence/worker code; old statements below that they do not exist describe historical checkpoints.

## G0 baseline

Baseline commit `2054e0637bf2d746b54f45a79720a2f05c96a0d9`: isolated original backend installation passed; all four original Python files parsed. An in-process ASGI check confirmed health 200 and arbitrary bearer activation 200. No original unit suite. Docker/PostgreSQL/Mosquitto unavailable.

## G1a secured compatibility API

Clean `.venv-verify` created with Python 3.12.10, then installed with `python -m pip install --require-hashes -r requirements-dev.txt`: pass. `pip check`: no broken requirements. `python -m pytest tests/unit/test_api.py`: **26 passed**, no warnings in clean environment. Ruff check and format check of API/config/test files passed.

Tests cover original health/envelope, truthful 503 readiness, disabled-by-default administration, arbitrary/malformed/missing credential rejection, valid admin activation, no credential storage/response leakage, tenant ID constraints, config shape/size bounds and isolated app state. This is a compatibility-hook security slice, not completed role/session/tenant authorization across inventory resources (those resources do not exist yet).

## Open acceptance gates

T01 PostgreSQL/Compose startup, T02 catalog, T03 assignment persistence, T06 concurrent DB deduplication, T07 incident persistence, T08 acknowledgement, T09 liveness, T10 durable 100-message test, T11 service restart, T12 full auth/device isolation, T13 browser end-to-end, T14 UI states, T15 P1 workflows and T16 hardware: **not run / not implemented**, not passed. T04/T05 pure measurement work is tracked separately as it lands; no broker, database or hardware proof follows from unit tests.

## G2a pure telemetry and measurement boundary

`python -m pytest` in the clean hashed environment: **104 passed** (26 API, 42 measurement/stability, 36 telemetry cases), no warnings. Ruff check and format check passed. These tests validate T04 examples (600 gross -> 10, 250 gross -> 3, net 150 -> 3), tolerance/negative/capacity/calibration/fault behavior, stability resets and last-known retention, threshold equality/zero/recovery, wire schema/identity/revision/size/malformed/retained checks and legacy net semantics. Duplicate JSON keys are rejected; **duplicate MQTT delivery and concurrent database identity constraints remain unimplemented**. No ledger/incident persistence or real liveness is asserted.

The pure state function requires distinct ordered samples; it deliberately relies on a future DB ingestion gate for delivery deduplication. A new config uses fresh state. No physical latency, UI latency, delivery/loss rate or sensor accuracy was measured. Simulator flow values are expected unit-test inputs, not observations from MQTT or hardware. Frontend has not been scaffolded; no screenshots or generated shadcn artifacts yet.

## Live process smoke

Started `.venv-verify/Scripts/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 19390`, checked actual HTTP with urllib, then stopped the test server. Four checks passed: `/health` 200 with original envelope, `/ready` 503, `/openapi.json` 200 with the three actual routes, `/tenant/activate` 503 with server credential unset. Evidence: [evidence/api-smoke.json](evidence/api-smoke.json). Generated actual schema: [openapi.json](openapi.json). API tests separately cover valid configured administration and 401 invalid credentials.

This smoke proves process startup and HTTP behavior only. No database/broker/physical hardware was contacted; nothing was pushed or deployed.

## Frontend-first checkpoint - 2026-11-27

The user reprioritized frontend and a detailed contract while services remain unavailable. This checkpoint validates frontend behavior against an explicitly labeled development adapter; it does not close real backend/MQTT/hardware acceptance.

| Check actually run | Result |
|---|---|
| Python `python -m pytest` | 108 passed (including 4 proposed-contract/fixture checks) |
| `pnpm test` (Vitest) | 22 passed across 3 transport/proxy/preview test files |
| `pnpm check` | 0 errors, 0 warnings |
| `pnpm format:check` | pass |
| `pnpm build` | adapter-node production build passed |
| Clean `pnpm install --frozen-lockfile` in a separate copy without node_modules | pass; lock unchanged; prepare sync passed |
| `pnpm test:e2e` using installed Chrome, fresh isolated dev server on 5174 | 9 passed, 1.9 minutes |
| `node scripts/verify-production.mjs` | production ignores preview flag, no sample login HTML, preview credentials cannot sign in, no fixture fallback on API failure, cross-origin write rejected; fixture data excluded from server bundles/maps |
| `pnpm audit --json` | 0 reported advisories at all severities; snapshot only |
| Ruff on backend/app and tests/unit | pass |

The nine browser workflows cover desktop and emulated 390 px mobile overflow/navigation, light/dark persistence, all principal routes and 404, product create/edit/archive/duplicate and empty search, zero vs unknown vs offline last-known stock, acknowledgement without resolution, device registration without fake calibration, sign-out/protected routes, location/bin creation, assignment baseline reset without ledger delta and API outage/recovery without zeroing values. Dialog triggers/sign-in wait for client readiness; mobile navigation closes the sheet. Existing original backend tests remain passing.

Production runtime checks initially passed while an unused dynamic preview chunk was still emitted. Artifact inspection caught it; the build now resolves that module to a fixture-free disabled target. The final verification checks both runtime access and server JS/map content, rather than relying on the UI flag alone. Historical failed browser attempts during development were fixed (early hydration clicks and a transient HMR syntax overlay); final isolated full run is 9/9. Windows pnpm progress writes to stderr; the launcher uses the actual exit code and restores the caller's PATH.

Screenshots (sample data only):

- [Desktop overview](evidence/screenshots/overview-desktop.png)
- [Dark overview](evidence/screenshots/overview-dark.png)
- [Mobile overview](evidence/screenshots/overview-mobile.png)
- [Bin detail](evidence/screenshots/bin-detail.png)

Normal FastAPI v1 authentication/persistence routes are not implemented. No real PostgreSQL/Mosquitto install, live MQTT run, migration upgrade, physical sensor test, actual mobile hardware test, Safari/Firefox coverage or comprehensive accessibility audit was performed. Settings service health stays unknown in preview. P1 reports/CSV/manual stock/remote calibration remain deferred. No benchmark latency/delivery/accuracy claim follows from these checks. Nothing was pushed, published or deployed.
