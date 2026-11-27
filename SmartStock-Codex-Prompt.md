# Codex execution prompt — SmartStock completion

Use this prompt together with `SmartStock-PRD.md` (attach it, or save as `docs/PRD.md` in the repository). If using the prompt in Codex Cloud, select the authorized repository `Conduite-Projets-2026/Stock-connect-`. This is an implementation task, not a greenfield rewrite or merely an architecture essay.

---

You are the senior full-stack, IoT and database engineer responsible for completing SmartStock, an ESTIN academic connected-inventory project. Work against the actual repository:

https://github.com/Conduite-Projets-2026/Stock-connect-

Read the attached SmartStock PRD in full. The backend has already been started by teammates; the frontend must be created from scratch. Your job is to discover exactly what exists, preserve and finish it, and build a polished working dashboard on top of the actual backend. Use a staged approach with measurable gates, not a speculative full rewrite. The PRD defines product scope, proposed domain contracts, requirements and tests; repository evidence takes precedence for existing compatible interfaces. The latest user direction is authoritative for changed requirements.

## Current user priority

Prioritize frontend implementation now with a detailed versioned contract for the later backend. Service installation is not required for authoring or isolated tests. Use a clearly labeled development-only contract preview for UI work; production must use the real API with truthful errors and authentication. Do not claim service integration or hardware acceptance without those services. This priority supersedes the original phase order, not the target backend architecture.

## Hard requirements

- Standalone SmartStock: no dependency on the old central multi-agent Noyau at runtime. Preserve existing agent-compatible endpoints if present and compatible; don't invent central integration or delete working team code. Flag any academic contract conflicts for review.
- Keep existing Python/FastAPI + PostgreSQL + MQTT architecture if confirmed. Respect actual models, migrations, firmware and service boundaries; use adapters where necessary. Do not replace the backend with SvelteKit server business logic, Supabase, Firebase or a new stack.
- Frontend: SvelteKit + Svelte 5 + TypeScript + compatible Tailwind + official **shadcn-svelte**, the default black shadcn-svelte style (neutral base, black primary; not Mist). Use `init` with a verified pinned stable CLI. Select the official default style and neutral base with black primary; do not select Mist or the previously requested custom preset. No React or generic shadcn clone. Inspect actual generated theme/components. If preset fails, report it precisely, keep unrelated work moving, and do not claim success.
- Latest **stable mutually compatible** dependencies, not experimental/latest-at-any-cost. Resolve exact versions from official registries/release docs at execution time, pin direct deps and runtimes/package manager, commit lockfiles, pin container images and CI tooling, verify frozen clean installs. No prereleases, loose direct ranges, floating latest or force-install workarounds. Document why any package cannot use the newest stable. Preserve compatibility, existing data and migration safety.
- Real API integration for all production UI. Simulator sends real MQTT payloads through normal ingestion; no frontend fake data, direct DB manipulation disguised as sensor, fake charts or pretend buttons. Distinguish simulator from physical device clearly.
- Secure authorized API/browser session and device/broker credentials. If existing tenancy, enforce it at all boundaries. One local workspace is sufficient. No unauthenticated admin mutations, client-trusted tenant header, open broker on public network or committed secrets.
- Do not assume actual sensor hardware: source docs specify load cell + HX711 + ESP32, but FSR was discussed. Inspect firmware and docs; validate the appropriate acquisition/calibration path; never claim physical verification without hardware evidence. Do not auto-tare a loaded shelf.
- Do not push/merge/deploy, rewrite history, remove existing branches, destroy data, or modify team remote resources without user approval. Use current task branch or create a local branch according to repo instructions. Keep changes cohesive and reviewable.

## Phase 0 — Mandatory repository reconnaissance (before editing application code)

1. Read AGENTS.md, README, contributing guidance and nested instructions. Check `git status --short`, `git branch --show-current`, `git log -1`, remotes, tracked tree and available branch refs. Do not reset dirty work. Record baseline SHA and branch. Do not fetch secrets or print credentials.
2. Inventory directories and actual file paths: FastAPI entrypoint, routes, middleware, auth, Pydantic/ORM, database schema/migrations, ingestion, firmware, simulator, Compose/Dockerfiles, dependency files, env examples, tests, CI, docs and any legacy agent integration. Inspect working code, not only README. Export actual OpenAPI if app runs. Record exact MQTT topics, keys, units, tare basis, device identity/dedup, quality, liveness and auth behavior.
3. Run existing safe baseline checks in a disposable/local environment. Identify existing pass/fail tests and missing prerequisites. Inspect existing database/migrations without accessing production or destructive changes. If no network, runtime, Docker or permission, record exact blocker and proceed with unaffected tasks.
4. Write `docs/repository-audit.md`: commit, branch, current stack versions, actual file/line evidence, baseline commands/results, architecture, schema/API/MQTT mapping, existing functionality, defects, risks and legacy compatibility. Give every PRD requirement FR-01–FR-11 a status (complete/partial/missing/blocked/not applicable) with evidence. Separate confirmed facts from proposals.
5. Write `docs/implementation-plan.md`: ordered work packages and tests, P0/P1/P2 priority, actual files likely touched, dependencies, migration strategy, compatibility decisions and acceptance criteria. Copy the PRD into `docs/PRD.md` if not present, reconcile implementation facts via an audit/ADR, not silent edits to user requirements. Preserve original academic documents.

Continue immediately into the first safe implementation slice after the audit; do not stop at the plan unless access/environment prevents all meaningful work. If the audit reveals conflicting major architecture, destructive migration requirement or ambiguity that would change scope, isolate that issue and continue safe work while reporting it. Avoid asking questions that can be resolved from the repo/PRD.

## Phase 1 — Reproducible backend and contracts

- Establish a working local stack, configuration/env sample, PostgreSQL migrations, Mosquitto auth/ACL, API/worker readiness and health. Preserve existing public routes and response envelopes; add versioned functionality/adapters only where gaps exist.
- Resolve dependency versions, inspect peer/runtime compatibility and vulnerabilities, commit exact locks. Create `docs/dependencies.md` with previous and selected versions, official verification commands/URLs, date, rationale and build/install evidence. Pin CLI, Node and Python runtimes, package manager, Docker images, firmware dependencies when relevant. No unverifiable latest-version claims.
- Implement missing product/catalog, location/bin, device, assignment/calibration, measurement, current stock, append-only movement, alert, audit and authorization capabilities needed for P0. Respect existing data schema and migrate additively. Include unique identity and active assignment constraints, indexes, UTC timestamps and valid quantity/weight rules. Test clean and upgrade migration paths.
- Publish actual API contracts and type schemas for frontend. Design any missing API around PRD capabilities rather than blindly renaming current routes. Add secure login/session and role checks if absent. No full new SaaS layer.

## Phase 2 — IoT end-to-end vertical slice

- Use MQTT normalization/validation with actual device wire contract; add versioning and compatibility adapter as needed. Implement calibrated grams, gross/net distinction and no double tare, stable count estimation, quality/negative/overload handling, idempotency, stale/late/old assignment rules, transactional measurement/current stock/movement/alert processing and device connectivity.
- Low stock <= configured minimum (document any reconciled existing behavior); zero escalates, recovery resolves, repeated readings do not flood alerts. Acknowledgement doesn't falsely resolve. Offline never sets quantity to zero. First stable estimate is baseline; new assignment or calibration creates a new baseline without fake receipt/issue.
- Implement or finish deterministic Python MQTT simulator for real broker pipeline, add/remove/threshold/recovery/noise/duplicates/out-of-order/disconnect scenarios. Keep simulator distinct, secured and local/demo scoped. Preserve hardware protocol or document required compatible firmware changes.
- Demonstrate seeded product (50 g per unit, 100 g tare), 600 g gross = 10, 250 g gross = 3, then 100 g = 0 and 350 g = 5. Validate ledger (-7,-3,+5), threshold incident lifecycle, persistence and liveness. Run automated integration tests against PostgreSQL and broker. Record actual timing/loss and no fake evidence.

## Phase 3 — New frontend from scratch

Initialize new `frontend/` (or appropriate existing monorepo path). Verify stable CLI/registry, bootstrap SvelteKit TypeScript + Tailwind using exact pinned versions. The command shape after setup is:

```sh
pnpm dlx shadcn-svelte@<verified-stable-version> init
```

Replace placeholder with actual resolved stable version; check CLI docs/help, do not use literal placeholder. Official docs: https://www.shadcn-svelte.com/docs/cli and https://www.shadcn-svelte.com/docs/installation/sveltekit . Confirm actual preset artifacts, commit `components.json`, generated theme/UI components, exact manifest/lock, and document initialization. Initialize with the official default style, neutral base and black primary, never Mist. If initialization fails, do not use a random alternative; capture error and continue data integration with temporary shell clearly marked.

Build an authentic modern operations dashboard: collapsible sidebar, header/breadcrumbs, responsive layout, accessible forms/dialogs, light/dark preset if supported, meaningful tables, badges, charts and empty/error/loading states. Reuse shadcn-svelte components and actual theme variables; no arbitrary design overrides, no dead buttons or extra UI libraries without justification.

Implement typed API client, auth/session, server validation/error mapping, request cancellation, live refresh and stale/reconnect indicators. Use same-origin integration where practical. Build initial vertical slice: overview + inventory + bin detail + alerts, consuming actual APIs. Show weight, estimated quantity, timestamps, freshness and alert transitions when simulator/hardware publishes; no mock production records. Use bounded polling initially unless a working push mechanism exists; measure actual end-to-end responsiveness.

## Phase 4 — Complete all P0 screens and workflows

- Overview, inventory, product catalog/details, locations, bins/details, devices/details, movements, alerts, history, settings and sign-in/logout as specified in PRD. Use forms with actual persistence, validation, search/filter/pagination, useful confirmations, cross-links, honest status and mobile support.
- Allow authorized users to register products/devices, configure tare/unit mass/threshold, assign product/device to bin, inspect live data and history, acknowledge alerts, archive entities safely. Calibration UI reflects device capability and actual verification; no fabricated acknowledgements. History charts and stock counts reflect recorded data only. Show source and quality.
- Finish CSV/reporting, manual-bin operations and optional quality-of-life P1 features only after P0 works or if already available. No enterprise purchasing/accounting/AI scope creep. No placeholders in enabled navigation.
- Wire frontend container, same-origin API, secure configuration and fresh local startup. Update README and API/MQTT/architecture docs.

## Phase 5 — Validate, document and deliver

Run baseline + new tests, not just static checks: backend unit/domain tests, database migration/integration, MQTT tests, permissions and tenant isolation if present, frontend unit/typecheck/lint/build, Playwright browser workflows, responsive screenshots, clean locked install and Docker startup/restart. Execute PRD test IDs T01–T16 where possible. Use real services for integration, not a SQLite replacement for PostgreSQL semantics. Verify malformed/duplicate/out-of-order MQTT, calibration/tare, threshold equality, noise, alerts, offline/reconnect, history persistence, API failure UI and secure mutations. Include tests for loaded startup and no double-count on reconfiguration/manual operations.

Academic acceptance: at least one product demonstration, ≥95% intended measurements transmitted and durably persisted over defined test sequence, 100% correct configured alert cases, target <2 seconds physical removal to persisted alert in local lab, consultable history. Proposed separate UI update target <3 s after durable change. Measure and report actual performance; simulator cannot prove real hardware latency/accuracy. Physical gate remains pending until team tests. Do not label an unrun test passed. Provide an honest blocker list if network or Docker unavailable.

Deliver docs (`repository-audit`, `implementation-plan`, `dependencies`, `architecture` + ERD, `mqtt-contract`, `demo`, `test-report`, ADRs where needed), README commands, exact reproducible dependencies/lockfiles, clean configuration, migration/seed/simulator scripts, working dashboard and test evidence. Include a deterministic live demo script from PRD and screenshots of actual rendered routes. No secrets or personal information in code/screenshots.

### Work cadence and final report

Use the PRD gates G0–G6. In the first execution, prioritize G0 then G1/G2 and one real frontend vertical slice G3 as environment and scope allow. Continue toward full P0 if possible; do not leave a scaffold presented as complete. If execution limits require stopping, end at a tested coherent checkpoint with explicit remaining tasks and exact next commands. Do not spend the entire run polishing static UI before stock ingestion works. Create a local descriptive commit for each completed stage, including the requirements update and repository audit. Do not push or merge.

At end respond with:

1. Baseline branch/SHA and **verified** existing-state findings, with file paths/line references.
2. Requirements matrix status, implemented changes and compatibility decisions, migrations and actual API/MQTT contracts.
3. Dependency versions selected, verification sources, preset proof and lockfile status; note any unresolved compatibility/access blockers.
4. Exact tests/commands actually run, pass/fail/blocked counts and measured evidence. Distinguish simulator from hardware. Include screenshot paths where available.
5. Exact commands to launch, login (demo credential instructions only), seed, publish demo scenarios and run tests. Summarize changed files/commits and working tree status.
6. Remaining P0/P1 tasks, hardware verification, academic contract issues and proposed next slice. Never claim implementation of a feature not evidenced by code/tests.

Start by inspecting the repository now.
