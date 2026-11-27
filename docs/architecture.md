# Architecture and boundaries

## Current implementation at this checkpoint

```mermaid
flowchart LR
  C[Local admin client] --> A[FastAPI health / readiness / legacy activation]
  A --> M[Explicit transient config per app instance]
  P[Telemetry parser + Decimal stock rules] --> T[Automated unit tests]
  S[Original interactive simulator] --> B[External MQTT broker - not running here]
  B --> W[Original subscriber]
  W -. missing endpoint; not integrated .-> A
```

No database, user session, real stock route or frontend exists at this checkpoint. Domain modules are isolated from I/O and do not own ingestion, stock authority or durability. `/ready` deliberately returns 503; `/health` is process liveness only. Legacy activation is disabled without server configuration and secured by a constant-time verified administrator bearer token; this is not dashboard authentication. Tenant config remains transient and contains no stored admin token. Existing agent manifest is academic source and advertises currently absent endpoints.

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
