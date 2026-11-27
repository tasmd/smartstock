# SmartStock — Product Requirements Document

**Version:** 1.0 (implementation baseline, pending repository and hardware audit)  
**Date:** 27 November 2026  
**Product:** SmartStock / Connected Stock (Stock connecté par pesée automatique)  
**Repository:** https://github.com/Conduite-Projets-2026/Stock-connect-  
**Context:** ESTIN, ISIC / IoT, 2026–2027 academic project  
**Target demonstration:** 16 December 2026, subject to the extension noted in L4  
**Audience:** project team and Codex engineering agent

## Latest execution priority (27 November 2026)

Build the frontend first against a detailed, versioned backend contract while PostgreSQL/MQTT services are unavailable locally. Backend authoring and unit tests may continue without services; real integration acceptance still requires them. An explicitly labeled development-only UI preview may use contract fixtures. Normal/production mode must never fall back to those fixtures, bypass authentication or claim simulated data is live. This supersedes gate ordering that requires a fully implemented API before frontend work, while retaining backend authority and all eventual security/durability acceptance criteria.

## 0. How to use this document

This is the working technical/product specification, not a claim that the software already exists or a replacement for the academic L1–L8 deliverables. Requirements labeled P0 are necessary for the final demonstrable system; P1 are useful completion work after P0; P2 are future work. Codex must record requirement status with evidence at the current commit before changing code. Preserve working team contributions and compatible existing contracts. Proposed API paths, table names and technology details below are target contracts, not discoveries about the repository.

### Source and decision hierarchy

1. Latest user direction: retain and finish the started backend; build the frontend from scratch using the default black shadcn-svelte style (neutral base, black primary; not Mist); select and pin newest mutually compatible stable dependencies. The previously established direction is a standalone stock application, not a central multi-agent integration.
2. Existing repository: source of truth for implementation state, schemas, tests and working contracts (not automatically for new requirements). Audit before restructuring.
3. L1, completed L2 charter, L4, team task list, project presentation and exercise: source of business goals, hardware baseline, academic success metrics and ownership.
4. This PRD's proposed engineering decisions: resolve missing details explicitly in an audit/ADR; use conservative defaults if safe and document deviations.

**Audit limitation:** ChatGPT's GitHub connector returned HTTP 404 for both repository metadata and fetch, and an installed-repository search returned no matching repository. No branch, file, commit, route, database model, dependency version or test result was verified. The user reports backend work has begun and frontend work has not. Codex must inspect the authorized checkout. Do not infer that the repo is empty or inaccessible to Codex.

### Reconciliation of the supplied documents

| Topic | Source position | Working decision |
|---|---|---|
| Product | Academic prototype for automated inventory by weight, at least one product | Keep that measurable MVP; provide useful inventory administration and multi-bin support without claiming industrial readiness |
| Frontend | L4 and task list O3 originally specify HTML/CSS/Jinja2 embedded in Noyau | Superseded: standalone SvelteKit UI, default black shadcn-svelte style (not Mist) |
| Central integration | Agent manifest, activation/deactivation, webhooks to Noyau, exchanges with other agents, integration contract | Not a standalone runtime requirement. Retain existing interfaces if inexpensive, behind compatibility boundary; do not implement missing central contract blindly or delete existing code. Confirm academic evaluation implications with team/supervisors. No contract documents were supplied. |
| Tenancy | L4 includes multi-tenant storage and MQTT isolation | One local workspace is enough for demo; preserve and enforce any existing tenant boundaries. If tenancy exists use it end to end; do not replace it with a hardcoded or client-trusted tenant. Full SaaS onboarding/billing excluded. |
| Sensor | L1/L2/L4 and presentation specify load cell + HX711 + ESP32; FSR has been discussed separately | Confirm actual hardware. Maintain abstract measurement input; HX711 path is documented baseline, FSR path needs its own ADC/force calibration and tolerance evidence. Do not assume interchangeable wiring or accuracy. |
| Threshold | Sources use both “reached” and “below” the configured threshold | Proposed rule: low stock when quantity <= minimum, zero is out of stock, recover when above minimum; document in API/UI/tests and reconcile current behavior. |
| Planning | Presentation says 5 two-week sprints, L1 says 4 sprints, L4 target 3 Nov–16 Dec; task list 35 tasks vs L4 regrouped 25 | Use current implementation gates in this PRD, not fictional completion or dates. Team should reconcile academic plans. |
| Deliverables | L1/L2 names are swapped in some task-list entries | Use completed charter and L1 mapping: L1 orientation, L2 charter, L3 meeting minutes, L4 plan, L5 execution report, L6 tracking, L7 bilan, L8 oral demo. |

## 1. Product vision and boundaries

SMEs, retailers, workshops and warehouses often count inventory manually. SmartStock converts calibrated, timestamped physical measurements into an estimated quantity, updates a persistent stock record, records movements and notifies staff about low stock and data-quality issues. It combines physical sensing and a usable inventory application.

### Goals

- Demonstrate adding/removing homogeneous items on an instrumented bin and see quantity change automatically without manual counting.
- Configure product catalog, bins/shelves/locations, associated devices, tare, unit mass and thresholds through the dashboard.
- Provide live inventory, traceable history and stock movement ledger, alerts, device health and data export.
- Run end to end locally with open-source components, reproducible container setup and a deterministic MQTT simulator when hardware is unavailable.
- Make the prototype understandable to the team, maintainable and demonstrable without access to a central agent platform.

### Non-goals

Enterprise ERP/WMS, purchasing and supplier workflows, financial accounting, forecasting/AI, automatic ordering, barcode/RFID automation, native apps, cloud-only operation, SaaS subscription system, industrial certification, arbitrary mixed-SKU weighing, exact counting for inconsistent unit weights, industrial high-load deployment. Optional barcode field is just catalog metadata. No hardware accuracy claims without experiments. No claim that a simulated demo validates physical performance.

### Users and access

- **Administrator:** manages users/workspace as applicable, products, locations, bins, devices, configuration/calibration, alert policies and audit records.
- **Stock operator:** sees stock, history and alerts, acknowledges alerts, records permitted manual stock operations and corrections, requests approved calibration actions if authorized.
- **Viewer:** read-only inventory, history, reports and device statuses. P1 if current auth supports only admin/operator and demo is secured.
- **Device identity:** publishes authorized telemetry only; never a human user or administrator.

Prefer existing secure authentication. If absent, implement minimal local username/email + password login with server-side authorization and secure session cookies, or a documented equivalent that preserves existing architecture. No public registration or default production passwords. Development seed credentials are explicit and local only. An unauthenticated simulator-only mode, if required, must be isolated, clearly marked and disabled by default. No access decisions based only on hidden UI controls.

## 2. Architecture and technical direction

```mermaid
flowchart LR
  W[Load cell + HX711 or validated FSR acquisition] --> E[ESP32 firmware]
  S[Python simulator] --> M[Mosquitto MQTT]
  E --> M
  M --> I[Python MQTT ingest worker]
  I --> D[Stock domain services]
  D --> P[(PostgreSQL)]
  A[FastAPI REST + optional SSE] --> D
  U[SvelteKit dashboard] --> A
  D -. authorized command + acknowledgement .-> M
  M -. device command .-> E
```

- Keep Python/FastAPI and PostgreSQL if confirmed; preserve existing ORM/migration system and directory layout. Paho-MQTT and Mosquitto are planned defaults; do not introduce another broker unnecessarily. Prefer dedicated ingestion service/container or one explicitly supervised consumer, not one MQTT consumer per API worker.
- Backend owns authoritative stock calculation, persistence, business validation, permissions and alerts. Firmware owns sensor calibration, sampling and connectivity; frontend never invents authoritative stock and never talks directly to MQTT or PostgreSQL.
- Frontend: new `frontend/` unless existing repository conventions require a different unused path; SvelteKit, Svelte 5 runes, TypeScript strict mode, Tailwind CSS compatible with preset, shadcn-svelte; Node LTS and pnpm unless repository already mandates another compatible manager. Prefer adapter-node or an equivalent documented server deployment; same-origin API reverse proxy/BFF with correct authentication and CSRF protections. Avoid duplicate backend in SvelteKit. One UI stack only; no React or Jinja2 as the primary dashboard.
- Local Docker Compose: database with persistent volume, Mosquitto with auth/ACL config, migrations, backend, ingestion, frontend, optional simulator profile. Service names and ports documented; use health checks, sensible start ordering, reconnects and readiness; do not publish PostgreSQL to LAN by default. Expose MQTT to hardware only where needed; no anonymous internet-facing broker.
- No paid services or mandatory internet connectivity at demo runtime. No Supabase/cloud migration unless explicitly requested later.

## 3. Functional requirements and acceptance criteria

### FR-01 — Product catalog (P0)

CRUD + archive, with search, category, SKU (workspace unique), name, optional description/barcode, unit of measure (pieces for weighed products), positive unit mass in grams for weighed products, optional default min/max stock levels. Product details show total estimated/known stock across assigned bins, location breakdown, recent movements and alerts. Unique SKU and valid mass required; prevent removal of referenced history; archive products instead of deleting. Do not recalculate old history when unit mass changes: version/snapshot config, create explicit rebaseline. Product with no bin shows unassigned/unknown, not a fictitious zero.

**Accept:** create a product, reject duplicate SKU and zero mass, edit metadata, assign to a bin, archive only after resolving active assignment (or require explicit guarded workflow), preserve historical records.

### FR-02 — Locations, shelves and bins (P0)

Locations represent storage areas; shelves/bins are named physical positions. Use simplest existing model; optional hierarchy location > shelf > bin. Each instrumented weighing surface has at most one active SKU and one active sensor assignment (multiple bins may contain same SKU). Store bin code, location, mode (`weighed` or, if supported, `manual`), capacity in units/grams where known, tare, minimum/optional maximum, current assignment, active state. Show search/filter, bin cards/table and detail. Handle empty, unassigned, uncalibrated, stale, offline and fault states separately from quantity zero. Moving a product/device or changing calibration requires a new assignment/config revision and recorded baseline. Prevent duplicate sensor binding, unsafe deletes and mixing SKU counts.

**Accept:** create two bins, assign a product, validate unique active device association, view sum per product and bin-level stock, archive without losing history.

### FR-03 — Device registry and connectivity (P0)

Register device ID, label, type (hardware/simulator), sensor type, firmware version when available, assigned bin, expected reporting period, last seen, last valid measurement and calibration status. Provide online/stale/offline/fault/never-seen states; proposed defaults 1 s publishing interval, stale after 3 expected intervals, offline after max(10 s, 5 intervals); configuration and tests must agree. Online means recent authenticated device contact, not necessarily valid weight. Heartbeat and valid measurement ages distinct. Show RSSI if available, not invented. Unknown or unauthorized devices must not create stock, must be logged/limited; optional explicit pairing flow. Simulators visibly labeled throughout.

**Accept:** valid telemetry updates last-seen; device disconnect becomes offline without resetting quantity; reconnect restores health; unregistered device cannot mutate inventory.

### FR-04 — Weighing, calibration and configuration (P0)

Capture measurements from calibrated sensor; record zero/reference points, measured values, scale/offset, unit, capacity, version, timestamp, operator, validation result. Hardware team validates reference weights, repeatability, mounting and usable operating range. Software stores product unit mass, bin tare and thresholds separately from raw ADC conversion. Firmware may use a moving average of 10 samples as planned, but choose sample rate/filter behavior consistent with latency and stability tests. FSR requires experimentally verified force-to-weight mapping and acceptable repeatability; if not adequate, use documented load cell alternative or clearly labeled simulator.

UI: guided empty-bin tare (explicit confirmation that bin is empty), calibration with known reference masses or configuration of existing calibrated device, validation, save and show last calibration status. Disable hardware commands until supported; provide documented manual calibration workflow rather than a fake success. Do not automatically zero a loaded shelf at power-up. Restore saved calibration or require verified empty bin. Remote tare/calibration P1 unless existing firmware supports it; require authorization, command ID, expiry, device acknowledgement and explicit failure/timeout. Do not mark device calibrated simply because a command was sent.

**Accept:** tare and unit mass are validated; calibration state gates authoritative estimates; physical configuration changes are logged and never rewrite history; restart with items loaded does not turn existing stock into zero.

### FR-05 — MQTT ingestion and authoritative stock estimate (P0)

Receive validated device measurements, normalize units and tare semantics, apply stable stock rules from §4, store measurement and update current estimate transactionally. Invalid, duplicate, out-of-order or unassigned messages cannot silently corrupt current stock. Store reason/status for rejected data as appropriate; limit error payload retention. No stock movement for every heartbeat or noisy sample. Log real transitions, not guessed transactions. Sensor status and data quality determine whether quantity is trustworthy.

**Accept:** simulated MQTT messages for 10 then 7 then 3 units create correct stock changes; duplicates and late records leave current state/movement count unchanged; malformed messages do not crash consumer; restart/reconnect resumes ingestion and persistence.

### FR-06 — Inventory movements and adjustments (P0 for automatic ledger; P1 for manual mode/adjustments unless existing core requires them)

Automatic movements represent accepted stable quantity deltas: initial baseline (not a sale), stock-in, stock-out. Record product, bin, prior/new quantity, signed delta, source (sensor/simulator/manual/rebaseline), timestamp, measurement/config references, actor where applicable and reason. Append-only ledger; corrections are compensating operations, never edits to history. No double count from both manual stock-in and later sensor reading. For weighed bins sensor estimate remains authority: reconciliation notes/approved rebaseline are distinct from a manual override; if temporary override is implemented, make source, expiry and return-to-sensor behavior explicit. Manual-only bins may support receipt/issue/adjustment with validation, required reason for adjustments, no negative quantity and idempotency. Manual stock cannot masquerade as IoT data.

**Accept:** ledger reconstructs state from baselines/deltas; operations on a manual bin (if enabled) persist once and reject negative stock; inventory totals do not double count; historical records remain linked to original product/config even after reassignment.

### FR-07 — Alerts (P0)

Low stock, out of stock, stale/offline device and invalid/anomalous measurement; overstock (P1 if max threshold set). Separate measurement/data-quality alert from stock alert. Low stock triggers at configured boundary, zero is critical/out-of-stock (one active stock incident per bin, severity escalates rather than duplicate low/out events). Detect threshold crossings and keep one active incident per bin/device/type; no duplicate alert every sample. Acknowledgement records user/time but does not resolve active condition. Recovery closes incident; new crossing creates new incident. Keep closed alert history. Evaluate sustained anomalous conditions rather than noisy single sample when appropriate. In-app notification center is enough; optional email/webhooks P2, legacy integration preserved only if already working. No notification claim without delivery evidence.

**Accept:** 10→3 with min 3 opens one low alert; 3→2 updates existing incident; 2→0 escalates; 0→5 resolves; repeated 3-unit messages do not create new active alerts; disconnection alerts without false low-stock event; acknowledge and filter work.

### FR-08 — History, reports and exports (P0 history, P1 exports/advanced reporting)

Persist timestamps for accepted measurements, quantities, stock transitions and alerts; filter by date range, product, bin and device. Chart weight and quantity separately with axes/units, explicit gaps for missing telemetry and source markers; no zero-filling or inventing history. Show raw/net mass if available and quality flags. Paginated tables, bounded time ranges, server-side aggregations/downsampling when needed. Export filtered stock/movements/history to CSV with consistent headers, UTC timestamps, correct authorization and CSV formula-injection protection. P1 summaries: stock in/out over selected period, frequently low items, offline time if derived from actual data.

**Accept:** after restart the historical session is retrievable; selected time and item filters are correct; export if implemented matches filtered data and is safe to open in spreadsheets.

### FR-09 — Dashboard and live updates (P0)

Authenticated app overview with current product/bin counts, known/estimated stock, low/out-of-stock counts, active alerts and device online/offline counts. Show recent movements, inventory health by bin, compact history graph, last refresh and system connection. Live update via existing mechanism; if absent implement bounded 1-second polling of relevant summary/detail views with cancellation, deduped requests, backoff and visibility awareness. SSE may be P1/used if repository already supports it; no mandatory websocket infrastructure. The UI must receive real API responses, not static mocked data. No synthetic trends or arbitrary percentages.

**Accept:** removing items via simulator or hardware updates the visible bin/quantity and alert without full reload; when API disconnects show last known data and freshness, not success/zero; after reconnection recover automatically.

### FR-10 — Simulator and demo mode (P0)

Deterministic Python MQTT simulator using the same authenticated broker/contract and ingest path as real firmware. CLI scenarios: normal steady stock; add/remove units; threshold crossing/recovery; noise/outlier; duplicates/out-of-order; offline/reconnect; malformed message test. Allow explicit device ID, bin setup, unit mass, tare, reporting interval, seed/randomness and controlled clock for tests. Simulator publishes realistic measurements, not direct DB edits; fixtures use only test/demo workspace. Document how to create a demo device and start/stop scenario. Optional UI demo panel P1, protected and demo-only; not a hidden production bypass.

**Accept:** clean local system can complete demonstrable flow without hardware; same backend and frontend behavior; clearly label source; real hardware remains a separate validation gate.

### FR-11 — Configuration, operations and security (P0)

Manage workspace name, display locale/timezone, authorized user access and existing tenant lifecycle as appropriate. Admin sees API/MQTT/database health without secrets, sensor reporting thresholds and application versions. Audit product/bin/device config changes, manual stock actions and acknowledgements. Readiness depends on core required services; display partial outages accurately. Do not allow dashboard to change infrastructure credentials or destructive DB resets. Local password/session rotation documented; reset demo data only via explicit development command and scope checks. Existing central activation/deactivation hooks must not delete user data automatically in standalone mode; preserve compatible interface with documented behavior and admin-reviewed retention rules.

## 4. Measurement and stock rules (proposed canonical semantics)

### 4.1 Mass and quantity

Canonical mass unit grams; integer quantity in pieces. Raw ADC counts are not mass. Physical calibration converts sensor values into calibrated mass. `gross_weight_g` is gross calibrated mass including empty container; `tare_g` is empty container/shelf offset not already removed by firmware. `net_weight_g = gross_weight_g - tare_g`. If device supplies calibrated net weight with tare already applied, use net directly; gross/net consistency check when both are present; never subtract tare twice. Persist explicit measurement basis and calibration/config revision.

For stable positive net mass and valid unit mass `w`, candidate count is `max(0, floor(net_weight_g / w + 0.5))` for nonnegative values (round-half-up). Prefer integer/fixed-decimal arithmetic or explicitly tested equivalent, not language-dependent banker's rounding. Example: tare 100 g, unit mass 50 g, gross 600 g => 10 units; gross 250 g => 3 units. Net -2 g may clamp to zero only inside measured negative-noise tolerance; large negative weight is invalid, not zero. Invalid/non-finite values, missing calibration, nonpositive unit mass or mass above sensor capacity produce unknown/anomaly, preserve last good estimate. Do not claim exact counts where item weights vary.

### 4.2 Stability and changes

- Proposed starting defaults for simulation: candidate must be stable across two consecutive accepted samples, residual to nearest integer <= 0.25 × unit mass; negative tolerance 0.1 × unit mass. These are tunable and must be validated against physical noise, sampling and required latency. Use a documented hysteresis/tolerance policy to avoid flapping near rounding boundaries. Faster firmware sampling/stability windows can meet latency while publishing around 1 s; do not blindly multiply delays across layers. A two-consecutive-sample policy at 1 Hz may exceed the <2 s end-to-end target; tune with measured evidence and test latency, not merely assert it.
- Persist valid raw history with quality status; only stable valid readings advance authoritative stock. Reject/flag out-of-tolerance readings; never coerce to zero. First valid stable sample creates baseline. Late samples can be recorded for history as late but cannot rewind current state. Sample identity (device + boot/session ID + sequence or unique message ID) enforces deduplication with DB constraint. Use receive time for liveness; device timestamp used for history only if plausible, flag clock skew and preserve both timestamps.
- On assignment/calibration change, define new revision; reject/flag buffered samples from old assignment rather than associating them with a new product. If legacy payload lacks revision, drain/reset safely and document limitations. Establish fresh baseline without fake receipt/issue.
- Transaction boundary: insert idempotent measurement, lock/serialize relevant bin state, update accepted estimate, create movement and alert transition atomically. Use unique keys/locks to handle concurrent ingestion and retries. If DB unavailable, bounded retry/backpressure; do not acknowledge loss as durable success; document actual QoS/client ack behavior.
- Product totals sum latest accepted quantities only once per active bin. Return stale/unknown counts separately; if some bins are stale, display partial/last-known total with freshness qualification. Do not sum unknown as zero. Empty bin differs from unknown.

## 5. MQTT contract (target, adapt existing protocol)

First inspect actual firmware, topic conventions and subscriber. Preserve compatible names via a single normalization adapter; document wire contract and version; never silently break existing team hardware. Suggested topics:

| Topic | Direction | Purpose |
|---|---|---|
| `smartstock/v1/devices/{device_id}/telemetry` | Device → worker | Calibrated measurement |
| `smartstock/v1/devices/{device_id}/status` | Device → worker | Heartbeat, online/LWT offline |
| `smartstock/v1/devices/{device_id}/commands` | Backend → device | Optional authorized calibration/tare |
| `smartstock/v1/devices/{device_id}/acks` | Device → backend | Command result |

If tenant-aware, include validated tenant segment (e.g. `smartstock/v1/{tenant_id}/devices/...`); backend derives tenant/device from authenticated registry, broker ACL and topic, not an arbitrary user-supplied header. Reject topic/payload mismatch. No broad wildcard publish permissions for devices. Worker credentials scoped to required subscriptions. Use QoS 1 where reliable delivery is required; duplicates expected, not exactly-once. No retained measurement replay as new stock; retained status/LWT only with freshness checks. Backoff/reconnect with bounded buffers; secure credentials, TLS when network crosses trust boundary. 1883 acceptable only for controlled local lab, with authentication and documented firewall/network exposure.

Example target telemetry (gross basis; sample IDs illustrative):

```json
{
  "schema_version": 1,
  "device_id": "esp32-demo-01",
  "boot_id": "boot-001",
  "sequence": 42,
  "measured_at": "2026-11-27T18:00:00Z",
  "weight_basis": "gross",
  "gross_weight_g": 600.0,
  "calibration_revision": 1,
  "assignment_revision": 1,
  "status": "ok"
}
```

Net-basis telemetry instead supplies `net_weight_g`, optionally gross with consistency validation. Legacy source task list specifies `capteur_id`, `poids_brut`, `poids_net`, `timestamp`, `status`; map them only after verifying units, tare meaning and identity behavior. Add explicit legacy limitations and migration tests. Missing status or fields must be handled intentionally; bound payload size, validate types and finite values, reject negative sequence numbers/unknown schema versions. Acknowledgements carry `command_id`, status and error if applicable; don't include secrets in logs.

## 6. Data model (logical, adapt existing schema)

Keep PostgreSQL. Map current tables before introducing migrations; existing French names are valid. All persisted timestamps timezone-aware UTC. Use primary keys, foreign keys, uniqueness, check constraints, transactional updates and tenant-safe query scopes as applicable.

| Entity | Essential attributes and constraints |
|---|---|
| Workspace/tenant, users/memberships | ID, name, role, account status, password/session metadata if local auth; scoped uniqueness |
| Products | ID, workspace, SKU, name, category, unit, unit_mass_g > 0 for weighed mode, default thresholds, archived_at |
| Locations/shelves | ID, workspace, label/code, optional parent, archived_at |
| Bins / bacs_stock | ID, workspace, location, code, mode, capacity, thresholds, active assignment, archive state |
| Devices | ID, scoped unique external ID, label, sensor type, source, firmware, expected interval, last_seen, last_valid_at, status |
| Assignments/config revisions | Bin/product/device, effective time, tare/unit mass/threshold snapshot, calibration ID/revision, end time; unique active bin/device constraints |
| Calibration | Device, revision, method, reference values, coefficients, capacity/tolerance, status, calibrated_at, actor |
| Measurements / mesures_historique | ID, workspace/device/bin/assignment, unique message identity, measured/received times, gross/net/basis, candidate/accepted quantity as appropriate, quality and source |
| Current stock | Bin/assignment unique, latest valid measurement, quantity nullable, state, accepted_at, config version; manual-only stock separate by mode |
| Movements | Product/bin/assignment, previous/current/delta, kind/source, measurement/operation idempotency reference, occurred_at, actor/reason |
| Alerts / alertes_log | Scope/bin/device, type, severity, state, opened/ack/resolved timestamps, quantity/threshold snapshot, actor; prevent duplicate active incident |
| Audit events | Actor, scope, entity/action, timestamp, safe change metadata |
| Optional device commands | Command ID, device, action, status, expiry, ack/result, actor |

Indexes: measurement by device/received_at and bin/measured_at; movements by product/bin/time; open alerts by scope/type; current assignments and stock lookup; tenant-prefixed indexes where applicable. For 1 Hz per device, storage grows; document retention, bounded queries, indexes and optional aggregate policy. Do not silently purge academic test evidence or existing data. Migrations must be versioned, tested on fresh DB and upgrade path with fixture; no destructive migration without backup and approval.

## 7. API contract (logical capabilities, proposed names)

First export current OpenAPI schema and map actual routes/status/errors. Keep existing public routes or add versioned adapters. For new capabilities use coherent `/api/v1` REST unless repo already defines another stable prefix. Use typed Pydantic schemas, explicit response bodies, pagination and structured errors (validation, unauthorized, forbidden, not found, conflict, service unavailable). Preserve existing envelope if present; do not add unnecessary double wrappers. Generate frontend types from verified OpenAPI or maintain one reviewed shared typed contract with drift check. Browser must never trust client tenant/user identity.

| Capability | Illustrative endpoints |
|---|---|
| Health / identity | `GET /health`, `GET /ready`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/me` |
| Overview | `GET /api/v1/dashboard/summary` |
| Products | `GET/POST /api/v1/products`, `GET/PATCH /api/v1/products/{id}`, archive operation |
| Locations and bins | `GET/POST /api/v1/locations`, `GET/POST /api/v1/bins`, `GET/PATCH /api/v1/bins/{id}`, assignment/config operation |
| Devices | `GET/POST /api/v1/devices`, `GET/PATCH /api/v1/devices/{id}`, optional calibration/command endpoints |
| Stock | `GET /api/v1/inventory`, `GET /api/v1/bins/{id}/stock`, optional manual stock operation |
| History | `GET /api/v1/measurements`, `GET /api/v1/movements`, optional CSV exports |
| Alerts | `GET /api/v1/alerts`, `GET /api/v1/alerts/{id}`, `POST /api/v1/alerts/{id}/acknowledge` |
| Live | polling of summary/bin/history/alerts or `GET /api/v1/events` if SSE chosen |
| Settings | authorized scoped config/roles/audit endpoints as needed |

List endpoints support appropriate search, filters, sort whitelist, limit/default/max page size and stable pagination. Time ranges UTC with validation. Writes return persisted state, appropriate status and field errors; conflict on duplicate SKU/device/assignment; no unsafe retries for non-idempotent writes. Use an idempotency mechanism for stock actions and commands. Expose API docs for dev/demo, not secrets. Legacy central endpoints (`/tenant/activate`, `/tenant/deactivate`, `/tenant/{id}/status`, `/config-schema`, `/exchange/notify`, `/health`) may remain supported if present; audit their behavior, never fabricate contract conformance.

## 8. Frontend product specification

### 8.1 Mandatory stack and design system

Initialize a clean SvelteKit + TypeScript project using the current stable Svelte CLI and compatible Tailwind setup. Use the official shadcn-svelte CLI and the default black style (neutral base, black primary; not Mist) requested by the user. This supersedes the earlier custom preset requirement. Verify the current official CLI options and generated neutral theme in the implementation environment. Resolve CLI versions first, then run, for example:

```sh
pnpm dlx shadcn-svelte@<verified-stable-version> init
```

This is a template, not a command with an actual version. Verify the current CLI help, project setup and preset initialization result before proceeding. Do not use Mist, copy React shadcn/ui components, or silently invent colors/font/radius. If default initialization fails, capture the output, try documented compatible stable CLI behavior, and report the blocker; use a clearly temporary neutral shell only if needed to continue unrelated work. Commit `components.json`, generated components, theme tokens, fonts/assets and exact dependencies/lockfile. Use the preset's actual icon library and typography, not an arbitrary override. Ensure no external font network requirement at runtime where legally redistributable/local assets are available.

Use generated shadcn-svelte components for sidebar, cards, buttons, tables, input/select, dialog, sheet, tabs, badge, dropdown, tooltip, skeleton, alert, toast and pagination where applicable. Install only needed components. Use an appropriate compatible chart library following current shadcn-svelte chart guidance; no library added simply for fashion. Reuse accessible components and theme tokens. Use light/dark appearance if preset supports it, with persistent user preference. Desktop-first but functional at tablet/mobile widths; no horizontal page overflow except bounded data table scrolling. Keyboard navigation, labelled fields, focus states, contrast and reduced motion. Status must use text/icons as well as color.

### 8.2 Navigation and routes

Suggested route map (adapt actual route conventions). All main app pages require authorization; settings operations additionally role-gated. Each list has clear primary actions, search, appropriate filters, stable pagination, skeleton, empty state, error/retry, confirmation for destructive actions and feedback after server success.

| Route | Screen and content | Priority |
|---|---|---|
| `/login` | Sign-in, validation, secure session and logout flow | P0 |
| `/` | Overview, KPIs, current stock/health, recent movements, alerts, live connection and chart | P0 |
| `/inventory` | Product and bin-level inventory, filter by location/stock/freshness, last measured time | P0 |
| `/products` | Catalog table, add/edit/archive, filter/search, SKU/category/weight | P0 |
| `/products/[id]` | Product details, quantities by bin, movement/history, alerts | P0 |
| `/locations` | Locations, shelves/bins grouping, creation and editing | P0 |
| `/bins` | Physical inventory grid/list, status, units/capacity, latest weight and sensor assignment | P0 |
| `/bins/[id]` | Live gross/net mass, quantity, config, assignment, device status, history graph and events | P0 |
| `/devices` | Device registry, online/stale/offline, hardware vs simulator, last seen | P0 |
| `/devices/[id]` | Device diagnostics, calibration metadata/workflow, recent readings, optional acknowledged commands | P0 |
| `/movements` | Time-ordered stock-in/out/baseline/rebaseline records, filters; manual actions if supported | P0 |
| `/alerts` | Active/acknowledged/resolved alerts, severity/type filter, acknowledgement and contextual links | P0 |
| `/history` | Measurements across devices/bins and dates, charts, quality flags and table | P0 |
| `/reports` | Filtered summaries and CSV exports | P1 |
| `/settings` | Profile/workspace, preferences, safe system health, authorized settings | P0 minimum |
| `/settings/users` | User/role administration if required beyond seeded local users | P1 |

Use navigation groups: Overview; Inventory (Inventory, Products, Locations, Bins); Monitoring (Devices, Movements, History, Alerts); Management (Reports, Settings). Hide unfinished P1 routes rather than ship dead links. Breadcrumbs on details, clear title, contextual actions, global alert count only if backed by data. Default UI language proposed English, with centralized strings and French-ready architecture; French localization P1 if needed for defense. No invented logo/brand design overriding preset; simple SmartStock wordmark is sufficient.

### 8.3 Dashboard layout and behavior

- Collapsible sidebar with active route and mobile sheet; top header with breadcrumbs, alert link, workspace when applicable, theme and account menu. Main content uses restrained dashboard spacing and responsive grid.
- Header: title, short useful subtitle, last update, connection state and relevant actions (add product, register device, etc.).
- KPI row: active products, monitored bins, low/out bins, online devices; optional alert count and movement metrics when useful. Distinguish unit counts from SKU counts; do not add incompatible product units together as an unqualified metric. Show unknown/stale counts.
- Main grid: stock trend for selected item/bin and recent alerts or inventory distribution; accessible labels and time filter. Only display capacity gauges if capacity configured; otherwise display quantity text. Show estimated vs last-known and simulated source explicitly. Use table/card responsive variants rather than multiple redundant widgets.
- Recent movements table with date, product, location, quantity change and source; click through to related detail. Alerts table with type, severity, affected bin/device, status and acknowledgement.
- Bin detail: primary quantity, net/gross mass, target thresholds, measurement quality, freshness, chart, product/device assignment and configuration form. Field help explains tare, unit mass, units and threshold. Separate device connectivity from measurement validity and stock severity.
- Calibration actions must be explicit, authorized and verifiable. Display pending/failure/acknowledged states; never show success solely based on request sent.
- State management: typed API client with abort, auth, error mapping and consistent query invalidation. SvelteKit load for initial data; Svelte 5 runes or a compatible stable query library only if justified. Preserve filters in URL where useful, don't store credentials in localStorage. Prefer SSR-safe code; close live subscriptions on navigation. Loading skeleton, useful no-data message and recoverable error UI on each route. Forms validate on client for UX and server for authority; disable duplicate submission and show field errors. No hardcoded production datasets; fixtures only for tests/demo seeding via API/database setup.

## 9. Versioning and dependency policy (mandatory)

Do not hardcode guessed November 2026 releases from this PRD. Codex must query official package registries and release documentation at execution time; exact versions depend on repository constraints and compatibility. Select latest **stable compatible** releases, not alpha/beta/RC/canary/nightly/next or arbitrary floating latest. If the absolute newest stable version conflicts, choose highest compatible stable release and document why, with upgrade path. Node/Python/PostgreSQL must be supported versions; prefer current LTS for Node and a supported compatible Python version, not a newly released runtime that breaks dependencies. Verify FastAPI/Pydantic/Starlette, ORM/migration driver, Paho callback API, SvelteKit/Svelte/Vite/TypeScript/Tailwind/shadcn dependencies and Node engine/peer compatibility. Do not perform unrelated major rewrites to chase versions.

- Frontend: query npm metadata (`npm view <package> dist-tags versions engines peerDependencies --json`), verify stable semver; pin all direct dependencies/devDependencies to exact numeric versions, no `^`, `~`, `*`, `latest` or mutable Git ref. Pin package manager in `packageManager`, Node in `.node-version` or repo convention and CI. Use `save-exact=true` (where applicable), commit `pnpm-lock.yaml` or chosen lockfile; clean install via frozen lockfile. Audit CLI-generated manifests and transitive lockfile. Pin scaffold and shadcn CLI invocations in docs. Do not use force/legacy-peer-deps to conceal conflicts.
- Python: inspect existing packaging. Pin direct dependencies exactly and lock transitive dependency graph with existing tool (uv, Poetry, pip-tools, etc.) or select a single compatible approach. Use frozen/sync install in CI/container; no unconstrained requirements. Verify available wheels and platform/runtime support. If using pip-tools, include hashes where feasible. Pin migration/test/lint tooling as well.
- Docker: explicit stable patch tags and record/pin image digests where available (Python, Node, PostgreSQL, Mosquitto). Never use floating `latest`. Do not upgrade PostgreSQL major against an existing volume without a tested upgrade path/backup. Pin GitHub Actions to audited full commit SHA where practical, comment release tag, avoid mutable untrusted actions. Firmware if maintained: pin board/toolchain/library versions (e.g. PlatformIO packages) and record exact versions.
- Create `docs/dependencies.md`: package/runtime, previous version, selected version, source URL or registry command, date checked, stability/compatibility justification, lockfile and clean-install outcome. Include vulnerability findings and decisions, not a fabricated clean audit. Update dependencies in cohesive commits and test before moving on. Dependency audit failures or no registry access are blockers to claiming latest stable verification, not grounds to invent versions.

## 10. Non-functional and security requirements

| Area | Requirement / verification |
|---|---|
| Latency | Academic target: removal → MQTT → correct persisted alert in <2 s under agreed local demo conditions (M7 in task list). Measure sensor/stability delay, broker/processing and UI separately. Proposed UI refresh target <3 s after durable update. Report sample size, environment, median/p95/max and misses; do not claim <2 s from broker-only timings. |
| Delivery | L2 target ≥95% of intended messages transmitted AND durably recorded during a defined test sequence; report attempted/unique received/unique persisted counts and duplicates/loss. P0 deterministic 100-message simulator test with expected 100 unique persisted under healthy local conditions. Reconnect tests report loss and recovery separately. |
| Alerts | L2 target 100% correct for defined threshold scenarios. Include equality, recovery, duplicates, stale state and invalid samples; record expected/actual. |
| Physical accuracy | L2 minimum one product demonstrated. Test empty, multiple known counts across usable capacity, repeated load/unload and noise; report error/accuracy and tolerance. Proposed target correct count in all pre-agreed homogeneous demo cases; validate with actual sensor, not a simulation. |
| Reliability | DB persistence across restarts; retry on transient network failure; no duplicate state transitions; transaction consistency; graceful shutdown, no infinite retry storm. |
| Access | Auth for UI/API and broker, permission checks on all reads/writes, tenant isolation if present, no direct browser DB access, no open administrative endpoints. |
| Secret management | `.env.example` placeholders, secrets ignored by Git, no production credentials or personal data in fixtures/logs; safe origin/CSRF/session handling, password hashing, rate limiting for login/ingest where relevant. TLS for external transport. |
| UX/accessibility | Keyboard operation, focus and labels, meaningful status indicators, responsive layouts, accessible charts/table alternatives, clear error/empty states. |
| Maintainability | Small domain services, typed API, migration history, test fixtures, concise ADRs, clean reproducible build, no unnecessary microservices or duplicate frameworks. |
| Observability | Structured logs with correlation/device identifiers, bounded retention; counters for valid/rejected/duplicate measurements, last ingest and health. No secret/payload dumps. |

## 11. Implementation plan and work packages

All stages are conditional on repository findings; status starts **unknown**, except user reports backend begun and frontend not started. Sequence gates rather than pretend all tasks are pending or complete. Suggested work branch `feat/smartstock-completion` or team convention. Create a descriptive local commit for every completed stage. Do not push. Never overwrite teammates' uncommitted changes. No push, merge, production deployment or destructive operation without explicit authorization.

| Gate | Work | Dependencies / exit evidence |
|---|---|---|
| G0: Audit | Inspect current commit, tree, branches, README, AGENTS.md, requirements/lockfiles, migrations, models, routes/OpenAPI, MQTT, firmware, simulator, tests, compose, CI. Identify legacy core hooks, current schema, actual hardware assumptions. Run baseline checks; write audit and requirement matrix. | Authorized checkout; file/line evidence and baseline logs, gap/compatibility list. |
| G1: Reproducible backend foundation | Fix startup/config/migrations, preserve contracts, lock dependencies, complete missing domain model and auth/scoping. Local Compose DB/broker/API health. | G0; fresh migration and upgrade test, API starts, existing tests preserved. |
| G2: IoT vertical slice | Normalize protocol, idempotent ingest, calibrations/assignments, stock math, ledger, alerts, status/timeout, simulator. | G1; simulator→MQTT→DB→API test passes. Can develop firmware and UI contract in parallel. |
| G3: Frontend foundation + vertical slice | Scaffold default black theme, typed API/auth/shell, dashboard, inventory/bins detail and alerts using real APIs. | G0 and stable API contract; G2 for full live proof. Preset verified, clean build, simulator change visibly updates. |
| G4: Complete P0 workflows | Catalog/location/bin/device admin, configuration/calibration metadata, movements, history, settings, empty/error/stale states. Secure integration. | G2/G3; browser flows + API test results. |
| G5: Polish/P1 | Reports/CSV, manual stock mode if useful, UI improvements, responsive/a11y, optional SSE/remote calibration if justified. | All P0 gates pass; optional feature backlog clearly marked. |
| G6: Final validation | Real hardware bench test with team; simulator reliability; failure recovery; security; fresh checkout install; docs, screenshots and academic demonstration evidence. | All software P0 + recorded physical test (or explicitly outstanding hardware blocker). |

Parallel ownership from L4 and team task list (roles, not status):

| Owner | Workstream |
|---|---|
| Brahimi Osema | Coordination, frontend/UI, live integration, GitHub, demo and documentation |
| Bouguerra Yassine | Mechanical prototype, embedded acquisition/calibration, Wi-Fi/MQTT firmware and simulator |
| Manadi Tasnime | MQTT protocol, Mosquitto, Paho subscriber, transmission/reconnect tests |
| Guechari Alicia | Backend/API, domain logic, auth/contract and alert behavior |
| Douak Nouh | PostgreSQL, migration/data isolation, Docker, DevOps and planning/test evidence |

Codex can implement software across these workstreams but must not claim it performed physical assembly, wiring or lab measurements. Ask team to verify physical sensor type, capacity, calibration and sample/publish period; only defer affected work. Preserve team branch strategy and coordinate migrations/firmware wire changes.

## 12. Test matrix and definition of done

Use existing test conventions; proposed pytest for Python, Vitest for frontend unit logic, Playwright for browser E2E, real PostgreSQL and Mosquitto integration tests. No tests relying on untracked external services. CI runs clean locked install, lint/format check, typecheck, unit/integration tests, migrations, production build and browser smoke tests; document resource-heavy local-only physical tests. Never weaken tests to make them pass.

| ID | Scenario / expected result |
|---|---|
| T01 | Fresh checkout, documented env, Compose startup, migration and seed; healthy services and UI login. |
| T02 | Product CRUD, invalid/duplicate SKU or mass validation, permission enforcement, archive/history protection. |
| T03 | Bin/device assignment and reconfiguration, calibration revision, no mixed-SKU count or duplicate binding. |
| T04 | Gross 600 g, tare 100 g, unit 50 g -> 10; gross 250 g -> 3; net 150 g -> 3 without double tare. |
| T05 | Negative beyond tolerance, NaN, malformed payload, unknown device, nonpositive mass, overload, unstable reading -> flagged/rejected; no false zero. |
| T06 | QoS retry, duplicate identity, concurrent duplicate, late measurement and old assignment revision -> no duplicate movement/current rewind. |
| T07 | Baseline 10, remove to 3, remove to 0, add to 5 -> correct deltas, one active stock incident, severity escalation and recovery. |
| T08 | Alert acknowledgement persists and doesn't falsely resolve active condition. Repeated low samples no duplicate alert. |
| T09 | Offline, stale, never seen and fault -> correct separate state; last known estimate retained and labelled; reconnect recovers. |
| T10 | 100 unique valid MQTT samples under healthy local conditions; count expected vs persisted, duplicate and invalid scenarios separately; measure latency. |
| T11 | Broker/API/DB restart and failure; consumer reconnection, no silent stock corruption, persistence after restart. |
| T12 | User roles and cross-tenant resource access if applicable; unauthorized device/topic and unauthenticated endpoint rejected. |
| T13 | Full browser flow: login, create product/location/bin/device, assign, configure, publish simulated data, observe live update, acknowledge, inspect history. |
| T14 | Frontend loading, no data, API failure/recovery, invalid forms, mobile/tablet desktop, keyboard navigation and theme. |
| T15 | P1 CSV/filter and manual stock operations (if shipped) -> authorization, safe CSV, idempotent no negative/manual double count. |
| T16 | Real hardware: verify actual sensor and mount, empty tare, known masses/counts, repeated add/remove, startup loaded, measured timing and reconnect. Record actual results or explicit pending. |

Definition of done: every P0 requirement maps to implementation files + test IDs + observed pass/fail/blocked. P1 features either pass tests or documented deferred. Clean clone uses locked dependencies; no secrets, broken links, placeholder features or fabricated graphs; existing data/migrations preserved; simulator and actual API power the dashboard. Review screenshots for major routes, accessibility and responsiveness. README gives setup, environment, ports, migrations, seed, simulator, hardware instructions, testing and troubleshooting. Document limitations and hardware calibration evidence separately. If hardware unavailable, label result **software prototype validated with simulator; hardware validation outstanding**, never “fully validated.”

## 13. Final demonstration script

1. Start stack from documented commands; sign in with demo-only account. Show healthy broker/API/DB and registered device with source type.
2. Configure SKU `DEMO-50G` (50 g nominal mass), location `Lab`, bin `Shelf A`, tare 100 g, min 3 and appropriate sensor capacity. Simulator or real calibration status must be honest.
3. Establish stable gross 600 g (10 units). Dashboard and bin detail update; show baseline and timestamp.
4. Remove seven units (gross 250 g, 3 units). Show quantity change, signed movement -7, threshold alert and measured latency.
5. Remove three more units to zero, show out-of-stock escalation. Add five to recover; show +5 and resolved alert.
6. Acknowledge an active test alert, disconnect device, observe stale/offline without changing last good quantity; reconnect.
7. Open history and movement ledger; filter and export if available. Restart services and confirm data remains. If actual weights vary, use measured unit mass/reference values and record real deviations rather than forcing demo numbers.
8. Show actual physical setup separately or explicitly identify simulator and remaining physical gate. Provide architecture, test evidence and limitations for L5–L8.

## 14. Required Codex deliverables and open decisions

Produce/update these files (adapt paths to repo conventions):

- `docs/PRD.md` (this document and documented decisions), `docs/repository-audit.md` (commit, branch, file/line findings, baseline commands, actual vs target), `docs/implementation-plan.md` (prioritized requirement-to-task matrix and dependencies), `docs/dependencies.md`, `docs/architecture.md` (including ERD), `docs/mqtt-contract.md`, `docs/demo.md`, `docs/test-report.md` and short ADRs where needed.
- Working backend and versioned migrations, firmware or documented hardware adapter as supported, simulator, SvelteKit frontend, locked dependencies, Docker Compose and CI. README with exact verified commands. E2E screenshots/test evidence, no secrets. Deliver final report with changed files, tests executed and results, blockers and remaining work, not a generic “done.”

Decisions to confirm during audit: actual sensor (load cell/HX711 vs FSR), exact payload units/tare/identity, existing DB schema/auth/tenant boundary, retained legacy integrations and academic contract obligation, current backend dependency/runtime compatibility, default black theme availability, reporting cadence/stability tolerance, desired UI language and hardware readiness. If access or contract evidence missing, proceed with safe compatible portions and explicitly mark the affected requirement blocked. No irreversible architecture or destructive migration based on speculation.

## 15. Sources and references

- `L1_DO_StockConnecté(1).docx`: goals, physical chain, formulas, risks, four sprint plan and L1–L8 mapping.
- `Conduite_Charte_SmartStock_complete-2.docx` plus two `Conduite_Charte_SmartStock*.doc` variants: academic scope, team roles, target ≥95% delivery, 100% alert scenarios and historical session; charter indicates one product MVP.
- `L4.pdf`, `L4-1.pdf`: equivalent extracted project-plan text, 25 grouped tasks, responsibility and dependency structure, planned dates 3 November–16 December 2026.
- `SmartStock_Liste_des_taches_equipe.pdf`: 35 detailed task IDs, planned MQTT payload, filter of 10 samples, tare, simulator, <2 s alert target, legacy integration routes and tenant isolation.
- `Conduite_orientation_equipe.docx`: earlier template/orientation, central-agent requirements and integration-contract references.
- `Exercise2_Team_and_Agent_Presentation.pdf`: product motivations, input/output, offline/anomaly alerts, stock history and exports.
- `Connected_Stock___IoT_Automatic_Weighing__1_.html` and duplicate `(1).html`: readable presentation content, hardware wiring, five-sprint draft, risk/mitigation and sensor-to-dashboard flow. Uploaded `.pptx` presentation is image-based; matching HTML used for its text, not treated as a separate implementation source.
- User's latest instructions and previous project direction: standalone management system, started backend, new shadcn-svelte dashboard default black theme, stable pinned dependencies, FSR discussion (not confirmed hardware).
- Official shadcn-svelte CLI: https://www.shadcn-svelte.com/docs/cli ; installation: https://www.shadcn-svelte.com/docs/installation/sveltekit. Verify official default black/neutral initialization in the implementation environment; the earlier custom preset is superseded.
- Repository URL above: access attempted but 404, no implementation claims inferred.
