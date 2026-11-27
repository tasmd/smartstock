# Architecture and boundaries

## Current backend authoring checkpoint

```mermaid
flowchart LR
  U[Browser dashboard] --> F[SvelteKit same-origin API boundary]
  F --> A[FastAPI - scoped v1 routes and sessions]
  A --> DB[(PostgreSQL)]
  MQ[Authenticated MQTT broker] --> W[Dedicated ingest worker]
  W --> DB
  F -. explicit development gate only .-> V[Contract preview and temporary session]
  V --> X[Process-local sample records]
  C[Versioned OpenAPI and shared Python DTOs] --> T[Generated TypeScript DTOs]
  T --> U
  P[Pure telemetry and Decimal rules] --> Q[Unit tests]
```

SvelteKit 3 / Svelte 5 / TypeScript / Tailwind / official neutral black shadcn-svelte Vega now power the frontend. Routes cover overview, inventory, catalog/product details, locations, bins/configuration, devices/details, ledger, alerts/acknowledgement, measurements and settings. They share typed requests, URL filters, server-loaded initial data, responsive sidebar, explicit errors, last-known retention and visible-tab polling. The frontend does not calculate authoritative stock.

Normal mode is only a transport boundary to the private configured FastAPI origin. It forwards session/CSRF and conditional revision headers; verifies same-origin writes; has bounded upstream timeout; uses no administrative token; never falls back to fixtures. FastAPI now registers v1 routes backed by PostgreSQL and session authentication. The dedicated MQTT worker writes measurements/current stock/ledger/incidents in one transaction. Code is authored; no live services or frontend integration were checked. Registered OpenAPI is docs/openapi.json; contracts/api-v1.openapi.json remains the frontend wire contract. See backend-setup.md for lock ordering, setup, limits and deferred acceptance.

The explicitly enabled development preview is guarded by SvelteKit dev mode AND SMARTSTOCK_PREVIEW=1. Its handler is dynamically imported only inside that gate; production ignores the flag. Separate preview session cookie and process-local records permit UI requests without services. Sample source labels, banner and reset behavior remain visible. Production verification checks no preview login, no fixture fallback and same-origin mutation rejection. Preview is not a second production business backend and cannot prove PostgreSQL, broker, real authorization or hardware behavior.

No real database or ingest pipeline exists yet. Pure domain modules remain isolated from I/O. FastAPI /ready intentionally returns 503; /health is process liveness only. Legacy activation uses a server-owned verified administrator credential, remains disabled when absent, and stores only transient configuration. Existing agent manifest is academic source and advertises currently absent endpoints.

## Target retained from PRD

FastAPI remains backend authority, PostgreSQL persistent state, one supervised MQTT worker, authenticated Mosquitto, firmware or distinctly registered simulator, SvelteKit/Svelte5 dashboard using official shadcn-svelte default black/neutral theme. Same-origin API/session integration, server-enforced roles and existing tenant scope. No Noyau runtime dependency and no second business backend in SvelteKit. Sensor type remains open until firmware/hardware evidence is supplied.

Proposed logical ERD below is **not a migration or discovered schema**:

```mermaid
erDiagram
  WORKSPACE ||--o{ PRODUCT : owns
  WORKSPACE ||--o{ BIN : owns
  LOCATION ||--o{ BIN : contains
  DEVICE ||--o{ CALIBRATION : versions
  BIN ||--o{ ASSIGNMENT : versions
  PRODUCT ||--o{ ASSIGNMENT : assigned
  DEVICE ||--o{ ASSIGNMENT : measures
  CALIBRATION ||--o{ ASSIGNMENT : configures
  ASSIGNMENT ||--o{ MEASUREMENT : records
  ASSIGNMENT ||--o| CURRENT_STOCK : has
  MEASUREMENT ||--o| MOVEMENT : produces
  ASSIGNMENT ||--o{ ALERT : raises
```

G1b must implement additive versioned migrations with scoped foreign keys/uniqueness and one active assignment per bin/device. Measurement identity, accepted stock, ledger delta and incident transition belong to one transaction. History remains tied to original product/config; reassignment starts new baseline. Deactivation/archive must never delete existing history. Full schema/API/role/session design and physical acquisition are still pending.
