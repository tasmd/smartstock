# SmartStock

Standalone connected inventory with a SvelteKit dashboard, FastAPI API, PostgreSQL storage and a dedicated MQTT consumer. Backend code is now authored against the frontend contract. **Live database/broker/container/browser integration checks have not been run**, as requested. All commits remain local.

[Backend setup](docs/backend-setup.md) covers migrations, account bootstrap, calibration, broker ACLs, simulator, startup commands, limits and deferred checks. [Changed backend files](docs/backend-changes.md), [plan](docs/implementation-plan.md), [PRD](docs/PRD.md) and [test report](docs/test-report.md) provide review context.

## Work without services

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --require-hashes -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check backend/app tests/unit
.\.venv\Scripts\python -m ruff format --check backend/app tests/unit
.\scripts\frontend.ps1 dev:preview
```

The frontend preview at http://127.0.0.1:5173/login displays its temporary credentials and sample banner. It works without services; data resets on restart. Production has no sample fallback. [Frontend setup](frontend/README.md) documents pinned tooling. The default black/neutral shadcn theme remains in place.

## Backend runtime

Use Python 3.12 and the hashed locks. API-only installation uses `backend/requirements.txt`; the worker and simulator need **both** that lock and root `requirements.txt`. Development uses `requirements-dev.txt`, containing both runtime sets and test tools. On POSIX substitute `.venv/bin/python`.

- `GET /health`: process liveness in the original envelope.
- `GET /ready`: migration/worker readiness; 503 when unavailable.
- `/api/v1/*`: scoped stock routes, sessions, configuration, history, alerts and diagnostics. [Wire contract](docs/backend-contract.md), [registered OpenAPI](docs/openapi.json).
- `POST /tenant/activate`: separate legacy administrative hook; disabled without `SMARTSTOCK_ADMIN_TOKEN`. Configuration is transient; the tenant header is never browser authorization.

Supply your own PostgreSQL URL and exact browser origin, apply explicit migrations and bootstrap an account with an interactively entered password. No default account/password exists. Start normal frontend mode with `.\scripts\frontend.ps1 dev` after following [backend setup](docs/backend-setup.md). Root `.env.example` is a template; Python does not auto-load it. Compose reads root `.env` and requires supplied secrets. Broker anonymous access is disabled and device ACLs are explicit.

`python subscriber.py` now launches the durable worker; it no longer forwards to an absent HTTP endpoint. `python -m simulator.producer --help` documents the continuous producer; `python -m simulator.interactive_simulator` retains the old module entrypoint with explicit registry IDs. Original `tests/stress_test_packet_loss.py` is a historical unauthenticated loopback tool, outside the unit suite; it is not a secured-stack persistence check and was not run.

No service startup, migrations against a server, MQTT publication, remote push, deployment or hardware verification was performed during this backend stage.
