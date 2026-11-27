# Repository audit - G0

Audit date: 2026-11-27. Remote: https://github.com/Conduite-Projets-2026/Stock-connect-.
Baseline: `main` at `2054e0637bf2d746b54f45a79720a2f05c96a0d9` (`changes`).
Local implementation branch: `feat/smartstock-completion`. Remote refs `main` and `alicia`; their backend entrypoint is identical. Original checkout was clean; the two supplied Markdown files were outside Git and are now committed. No AGENTS.md or contribution guide found in the checkout or searched ancestor directories. No remote mutations.

## Verified baseline

- `backend/app/main.py:12`: GET /health returns status/data/error envelope and process uptime.
- `backend/app/main.py:23`: POST /tenant/activate accepts any Bearer-prefixed value, trusts X-Tenant-Id, and stores plaintext token/config in process memory. No actual credential verification or durable tenant boundary. Secure this administrative compatibility hook before adding mutation routes.
- `backend/requirements.txt`: exact FastAPI 0.165.0, Pydantic 2.14.4, Starlette 1.10.0, Uvicorn 0.54.0 plus transitive pins; no lock generation inputs or hashes. PyPI confirms current FastAPI/Pydantic/Uvicorn stable versions match these pins.
- `subscriber.py:18`: legacy topic smartstock/{tenant_id}/shelves/{capteur_id}/weight. At line 21 the bridge forwards to localhost:8000/internal/telemetry, which does not exist. API container targets port 9000. Forward failures discard data; no durable acknowledgement semantics.
- `simulator/interactive_simulator.py:23`: tare 100 g, unit mass 20 g, 20 starting items, threshold 5. Legacy wire carries gross/net grams, tare, ADC, status and second-resolution UTC timestamp. No boot/message identity, configuration revision or persisted source registration. Status supports ok/overload/sensor_error. Action-triggered messages, not periodic telemetry.
- `tests/stress_test_packet_loss.py:31`: interactive broker loopback script; counts unique received sequence values, never database persistence. Not an automated test suite. No recorded accuracy/latency/delivery evidence.
- `mosquitto.conf:2`: anonymous TCP and websocket listeners. `docker-compose.yml:6` starts only Mosquitto with mutable 2.0 tag, LAN-exposed ports and no authentication/ACL/health check.
- `backend/dockerfile:2`: mutable Python 3.12-slim base, API health probe and Uvicorn on port 9000. Compose does not run API.
- `SmartStock.manifest.json`: advertises deactivate/status/config-schema routes that are absent. Preserve manifest as academic source; no conformance claim.
- `database/`, `firmware/`, `frontend/`, `docs/`: placeholders only. No ORM, migrations, tables, real firmware, auth/session, users, product/stock APIs or UI. No existing data migration to preserve was found; external team databases are unknown.
- Hardware remains unverified: manifest says load cells; subscriber labels FSR402; no firmware to resolve discrepancy. Keep input abstraction and defer physical assertions.

## Baseline checks and prerequisites

Windows, Python 3.12.10, Node 22.16.0, pnpm 10.23.0. Python is used in isolated `.venv`; host installations are unchanged. `python -m venv .venv` and `.venv/Scripts/python -m pip install -r backend/requirements.txt` passed. AST parsing passed for all four original Python files. An in-process ASGI baseline probe returned 200 for /health and 200 for tenant activation with an arbitrary Bearer token (audit-only tenant in a disposable process), confirming the authorization defect. OpenAPI route inspection showed only health/activation plus documentation routes. No original automated unit suite exists. Docker, psql/postgres, Mosquitto and uv commands are unavailable; common Program Files locations contain no matching server installs. Broker, PostgreSQL, migration, container and browser integration are unrun, not failed software assertions. No production resources accessed.

## Requirement status at baseline

| Requirement | Status | Evidence / missing acceptance |
|---|---|---|
| FR-01 catalog | missing | no product schema/routes |
| FR-02 bins/locations | missing | topic shelf ID only; no assignments |
| FR-03 devices | missing | arbitrary payload IDs; no registry/liveness |
| FR-04 calibration | missing | simulator tare only; no calibration records/firmware |
| FR-05 ingest | partial | subscriber forwards; destination absent, no DB/stock/dedup |
| FR-06 ledger | missing | no stock state or movement storage |
| FR-07 alerts | partial | simulator terminal warning only; no backend incidents/ack |
| FR-08 history | missing | no durable measurements or query API |
| FR-09 dashboard | missing | frontend placeholder |
| FR-10 simulator | partial | interactive MQTT producer; no deterministic persisted demo |
| FR-11 operations/security | partial | health and unsafe in-memory activation; no auth/broker isolation |

All software P0 gates remain open at baseline. Hardware T16 is blocked on team-provided hardware evidence. Local pure-domain verification cannot close T01/T10-T13 or the full ingestion acceptance.
