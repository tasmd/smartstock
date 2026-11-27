# Staged implementation plan

User direction: default black/neutral shadcn-svelte styling, never Mist; local descriptive commits for each stage; no push. Preserve existing FastAPI envelope and legacy topic via a documented adapter. PostgreSQL remains the persistence target. No Noyau runtime dependency.

## Current direction - backend authoring without integration checks

The user's latest request supersedes the frontend-first order below: implement the backend now and skip integration checks. G1b/G2b/G4 P0 backend code is authored: PostgreSQL migrations, workspace accounts/sessions, catalog/configuration routes, calibration evidence tooling, transactional telemetry/stock/ledger/incidents, acknowledgement, diagnostics, dedicated worker, authenticated broker configuration and continuous simulator. [Backend setup](backend-setup.md) gives concrete commands and limits; [review index](backend-changes.md) links changed files.

193 isolated Python tests pass, plus Ruff and PostgreSQL SQL/PLpgSQL parsing. No PostgreSQL/MQTT/Docker/live browser integration was run. Service acceptance in the gate table remains open despite completed authoring. P1 and physical work remain deferred. Earlier checkpoint sections below are chronological records, not current claims that these backend files are absent.

Local stages: `dce3291` storage/account tooling; `8474eac` authenticated v1 routes; `c873e9b` transactional ingest/worker/simulator/configuration. A final validation/handoff commit follows. Nothing is pushed. Publishing selected descendant tips gradually is possible; there is no automated schedule or remote authorization in this task.

| Gate | Priority / files | Acceptance and dependencies | State |
|---|---|---|---|
| Requirements | P0 root PRD/prompt, docs/PRD.md | remove old preset mandate; keep scope | complete |
| G0 audit | P0 docs/repository-audit.md | inspect baseline before application edits; actual requirement matrix | complete |
| G1a safe backend foundation | P0 backend/app, requirements inputs/hashed locks, env example, unit tests | credential verification, validated config, isolated application state, preserved health/envelope, honest readiness; frozen install and API regression tests | complete (G1a only; 26 tests pass) |
| G2a measurement contract | P0 backend/app/domain, tests, docs/mqtt-contract.md | pure grams/gross/net/round-half-up/tolerance/stability, revision/topic identity checks and no invented data; unit tests T04-T06 portions | complete (pure rules only; durable ingest pending) |
| G1b persistence and broker | P0 database migrations, backend repositories, Compose, broker ACL | actual PostgreSQL fresh/upgrade migration, scoped users/sessions/devices, authenticated broker, readiness; requires local services | authoring possible; integration runtime unavailable |
| G2b durable ingestion | P0 subscriber, simulator, transactional service | unique message identity + row locking + measurements/stock/ledger/incident atomicity, registered assignments, live liveness; T05-T12 with PostgreSQL/Mosquitto | depends G1b |
| G3 real UI slice | P0 frontend | stable pinned SvelteKit/Svelte5/Tailwind/shadcn, default neutral black tokens, typed API/session, overview/inventory/bin/alerts, no fixtures in UI; build/browser/T13-T14 | frontend implemented against proposed contract; real integration open |
| G4 P0 completion | P0 backend/frontend | catalog/location/bin/device configuration, history, archive protection, acknowledge, settings, audit | depends G2b/G3 |
| G5 P1 | P1 reports/manual bins/localization | CSV formula safety, no manual/sensor double count; hide incomplete navigation | after P0 |
| G6 validation | P0 docs/test-report.md, demo/architecture/dependencies | fresh install, simulator 100 durable messages, failure recovery, screenshots, physical lab T16 | physical team evidence outstanding |

## Compatibility and migration strategy

Retain GET /health and POST /tenant/activate response envelopes. Activation becomes an authenticated administrator compatibility operation: accepting any bearer string is a vulnerability, not a contract to preserve. Disable that operation without server-owned credentials. Never expose stored secrets. Keep transient tenant config explicitly transient until PostgreSQL lands; do not claim readiness or create fake telemetry success. No SQLite substitute for PostgreSQL tests.

Preserve the legacy topic and French weight keys. Legacy payloads without unique boot/sequence and configuration identity cannot meet idempotent-ingestion acceptance. Introduce a canonical v1 model and explicit validation adapter; document additions before changing the producer. Server registry supplies authoritative bin/tenant/calibration context. Test domain calculation independently now; only wire it to stock mutation inside a database transaction later. No per-API-worker MQTT consumer.

Use additive versioned migrations once a real schema exists. Constraints include workspace SKU/device uniqueness, one active product/device assignment per bin, unique measurement device/boot/sequence, append-only movement history and one active stock incident. No destructive resets or team branch rewrites.

## Next service-enabled validation commands

After the stack is implemented, record exact locked commands here; do not present proposed docker compose startup as working today. Install Docker Desktop with Linux containers or supply isolated PostgreSQL and Mosquitto before closing the service gates. Hardware sensor/calibration/report period and academic legacy obligations require team evidence; unaffected software work continues.

## Historical pre-frontend checkpoint status

Completed locally: requirements correction, G0 audit, G1a secured legacy API with hashed Python foundation, G2a isolated telemetry/measurement rules. All 104 unit cases and four live-process HTTP checks pass. G1 and G2 as a whole remain incomplete: no persistence or broker-backed mutation. Current FR-05 and FR-11 remain partial; other baseline requirement statuses remain unchanged. FR-07 has a tested pure condition classifier, not a persisted alert implementation.

Next implementation slice is G1b: PostgreSQL migrations/repositories, workspace users and secure browser sessions, device/assignment/calibration registry, authenticated broker configuration and service startup. Then wire G2b transaction and simulator through actual MQTT. Frontend G3 follows the verified API/session contract, with official default black/neutral shadcn theme. Neither missing Docker nor hardware prevents authoring future code, but each blocks claiming service/hardware acceptance here. No claim of full application completion at this tested checkpoint.

## Updated priority - frontend first (2026-11-27)

User direction now prioritizes frontend with a detailed contract for later backend implementation. Missing services block real integration acceptance, not authoring or unit/browser development. G3 no longer waits for live persistence: build against the separately versioned proposed v1 contract, with an explicitly labeled development-only preview transport. Normal/production UI must use the actual API and show unavailable/auth/error states rather than fixture fallback. Preview persistence is process-local only, has no hardware/durability claims, and must be impossible to enable in production builds. Preserve docs/openapi.json as the actual API; contracts/api-v1.openapi.json is proposed, not deployed.

New order: proposed contract and acceptance rules -> pinned SvelteKit/shadcn foundation -> operational frontend workflows and preview tests -> backend persistence/worker/session implementation -> live contract/integration checks. Keep per-stage local commits and no push. Future backend implementation consumes the same wire models; frontend DTOs are generated from OpenAPI to make drift visible.

## Frontend-first implementation handoff

The frontend now implements the planned routes and interactions against contracts/api-v1.openapi.json. Official shadcn Vega/neutral black theme and locally bundled Inter are generated and pinned. Development preview is isolated behind a dev-only server gate, separate temporary sessions and visible sample labels. Production forwards to the actual API and has no fixture fallback. Settings remains an honest read-only health/account view; reports/CSV, manual stock and remote calibration remain deferred P1, with no dead navigation.

Required next backend slice: implement contracts/models.py wire fields and docs/backend-contract.md semantics in actual FastAPI routes, PostgreSQL migrations/repositories and secure sessions, then replace preview validation evidence with real broker/API/browser integration. Keep docs/openapi.json actual routes distinct from the draft schema. No changes to backend authority or physical validation gates. Installation of services is needed for integration proof, not a prerequisite to writing more backend code.

Current requirement delta: FR-01/02/03/07/08/09/11 have frontend workflows/preview validation but remain partial until real persistence, security and ingest are implemented; FR-04 configuration UI does not perform physical tare/calibration; FR-05 retains isolated rules only; FR-06 ledger display has no real automatic ledger producer; FR-10 real MQTT simulator remains original/partial. No P0 completion is inferred from fixture-based browser tests.

Frontend validation checkpoint: 108 Python tests, 22 frontend unit tests and 9 isolated Chrome workflows pass. Production build and preview-exclusion checks pass; screenshots and exact scope are in docs/test-report.md. The Windows launcher is scripts/frontend.ps1. PostgreSQL/MQTT/session implementation remains the next live-backend gate; UI development can continue independently.
