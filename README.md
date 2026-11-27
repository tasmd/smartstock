# SmartStock

Standalone connected inventory project. The repository is being completed in local stages; the working API currently exposes process health and a secured legacy tenant activation hook. PostgreSQL persistence, real ingestion and the dashboard are not implemented yet. See [audit](docs/repository-audit.md), [plan](docs/implementation-plan.md), [PRD](docs/PRD.md) and [test report](docs/test-report.md).

## Local Python setup (PowerShell)

Tested on Python 3.12.10 / Windows. Use an isolated environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --require-hashes -r requirements-dev.txt
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check backend/app tests/unit
.\.venv\Scripts\python -m ruff format --check backend/app tests/unit
.\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 9000
```

On POSIX use `.venv/bin/python`. Only Windows clean installation is verified so far. API-only installation uses `backend/requirements.txt`; MQTT scripts use root `requirements.txt`. All three are hashed transitive locks generated from the matching `.in` inputs; see [dependencies](docs/dependencies.md).

- `GET http://127.0.0.1:9000/health`: process liveness, original status/data/error envelope.
- `GET /ready`: HTTP 503 until durable database/ingestion services exist. A health response is not a completed stock system.
- `/docs`: current OpenAPI; no credentials needed to inspect the contract.
- `POST /tenant/activate`: legacy compatibility administration only. Disabled (503) without `SMARTSTOCK_ADMIN_TOKEN`; invalid credentials return 401. There is no dashboard login yet.

To enable the compatibility hook locally, generate a secret **in your own terminal**, export it into the API process, and restart:

```powershell
$env:SMARTSTOCK_ADMIN_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(48))"
.\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 9000
```

Use `Authorization: Bearer <your generated value>` and `X-Tenant-Id: company_alpha` with body `{"config":{}}`. The secret must be 32-256 ASCII characters without whitespace; none is shipped. `.env.example` lists the setting; environment files are not automatically loaded. Never commit secrets or expose this development server publicly. Only this server-owned admin credential can choose the tenant; the tenant header is not a login or authorization boundary for future ordinary users. Activation config is explicitly in memory and is lost on process restart.

## Existing MQTT tools and limits

`subscriber.py`, `simulator/interactive_simulator.py` and `tests/stress_test_packet_loss.py` are original team tools, preserved for compatibility. They are interactive broker clients, not a validated end-to-end stock pipeline. The subscriber still targets the absent `http://localhost:8000/internal/telemetry` endpoint. The original Compose file starts an anonymous broker only and is **not** a secured completed stack. Use only an isolated local lab; authenticated broker/ACL and service Compose are the next infrastructure gate. No public test broker is required or used by the automated suite.

No login/seed/live inventory demo commands are available yet. Do not treat broker loopback packet counts as database persistence or hardware accuracy evidence. Physical FSR vs HX711/load-cell hardware remains unverified.
