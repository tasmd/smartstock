# Backend implementation and service handoff

Backend code is implemented locally against the frontend contract. PostgreSQL, Mosquitto, Docker and live browser/API integration checks were deliberately **not run**, per the user's request. The unit suite and SQL parser do not establish service acceptance. Nothing has been pushed.

Implemented: versioned PostgreSQL migrations; scoped products, locations, bins and devices; cookie sessions and roles; revision-guarded product updates/archive and assignment; persisted measurements, stock, append-only ledger and incidents; acknowledgement; connectivity/quality diagnostics; dashboard/settings; dedicated MQTT worker; canonical/legacy simulator; authenticated local broker configuration. The legacy activation hook remains a separate, explicitly transient compatibility operation.

## Work without services

From the repository root on Windows:

```powershell
.\.venv\Scripts\python -m pip install --require-hashes -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check backend/app tests/unit
.\.venv\Scripts\python -m ruff format --check backend/app tests/unit
```

Tests use pure domain functions, ASGI handlers with fake connections, repository doubles and the PostgreSQL SQL/PLpgSQL parser. They never connect to a database or broker. The frontend preview remains available through `.\scripts\frontend.ps1 dev:preview`.

## Later local service setup - commands not executed here

Use an isolated local database. The following is an operator procedure, not recorded integration evidence. Root `.env.example` documents configuration; Python does not automatically load `.env`. Export values into each Python process. Docker Compose reads its root `.env` automatically. Do not reuse an existing database volume under a different major version.

The Compose images are pinned by exact tag and registry digest in [image evidence](evidence/backend-images.json). PostgreSQL 19 uses a volume mounted at `/var/lib/postgresql`, following the [official image layout](https://hub.docker.com/_/postgres). API/worker build from repository root with `backend/dockerfile`. No frontend container is required for local development; use the pinned frontend launcher.

1. Supply PostgreSQL initialization password and an application connection URL. For host Python, the host is `127.0.0.1`; for Compose API/worker it is `postgres`. URL-encode the password in the connection URL. Never commit either value. Compose currently uses the initialization account for local lab setup; create a restricted application role and separate migration owner before any deployment. No deployment is configured or performed.
2. Create the ignored `.secrets/mqtt` directory. Generate the ACL for your own workspace/device IDs:

```powershell
New-Item -ItemType Directory -Force .secrets/mqtt
.\.venv\Scripts\python scripts/mqtt_acl.py --worker ingestion --device lab SIM-01 sim-01 |
    Set-Content -Encoding ascii .secrets/mqtt/acl
```

Create `.secrets/mqtt/passwords` using `mosquitto_passwd -c <file> ingestion`, then `mosquitto_passwd <file> sim-01`, entering distinct passwords interactively. Run the tool from your installed Mosquitto or the pinned Mosquitto image, with that directory mounted writable. `-c` is only for the first account; it replaces an existing file. The broker must be able to read both files. Worker credentials have read access only; each device credential can publish only its own two supported topics. Missing secret files prevent broker startup. Anonymous clients are disabled; the host port is bound to loopback. Remote hardware requires a separately configured TLS listener and controlled network exposure.

3. Supply worker credentials through `SMARTSTOCK_MQTT_USERNAME` / `SMARTSTOCK_MQTT_PASSWORD`. Then the proposed Compose sequence is:

```powershell
docker compose up -d postgres mosquitto
docker compose run --rm migrate
docker compose run --rm backend python -m backend.app.manage bootstrap --workspace lab --name Lab --email admin@example.local
docker compose up -d backend worker
```

Bootstrap prompts twice for a new password; no default password or account is installed. It refuses duplicate workspace/email rather than replacing an account. `manage user --workspace ... --name ... --email ... --role operator` adds another user with an interactive password. `manage disable-user --id ...` disables the user and revokes their sessions. These are trusted operator commands, never public endpoints. Migrations run explicitly, take a transaction-scoped advisory lock and verify recorded checksums; they are not run during API startup. There is no destructive downgrade/reset command.

For host Python instead of containers, configure the following values in your own terminal, then run the same `manage migrate` / `manage bootstrap` commands before starting Uvicorn:

```powershell
# Set SMARTSTOCK_DATABASE_URL privately to your local PostgreSQL URL first.
$env:SMARTSTOCK_ALLOWED_ORIGIN = 'http://127.0.0.1:5173'
$env:SMARTSTOCK_SECURE_COOKIE = '0' # HTTP local development only
.\.venv\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 9000 --no-proxy-headers
```

Use Secure cookies with HTTPS for deployment. Set the exact browser origin, with no trailing slash, in both host/container configuration. API binds to loopback in this procedure. The frontend's default private API origin is `http://127.0.0.1:9000`; start `.\scripts\frontend.ps1 dev` and sign in with your newly created account. Preview credentials are never accepted by the real backend. Browser cookies, Origin and CSRF checks remain active in normal mode.

## Registry, calibration and simulator

Create a product, location, bin and a device through the admin dashboard/API. For the simulator choose `source=simulator`, `sensor_type=simulated` and the external ID used in its broker ACL. Registration alone leaves calibration unknown. Record matching, operator-attested calibration evidence before assignment:

```json
{
  "source": "simulator",
  "reference_mass_g": 100,
  "observed_net_g": 100,
  "tolerance_g": 0.1,
  "recorded_at": "2026-11-27T00:00:00Z",
  "procedure": "Synthetic reference mass check; this is not hardware evidence."
}
```

Save evidence in your own file, then use:

```powershell
.\.venv\Scripts\python -m backend.app.manage calibrate --workspace lab --device <database-device-id> --actor <admin-user-id> --evidence <evidence-file>
```

Use the database ID for calibration; use the external ID in MQTT topics. The evidence source must match the registry, timestamp cannot be in the future, and observed mass must lie within the stated tolerance. The command saves a new revision, sends no hardware command, and cannot recalibrate an actively assigned device. Move the bin to a different verified device before recalibrating the old device. Hardware evidence requires an actual operator procedure; this software does not establish physical sensor accuracy or auto-tare a loaded shelf.

Configure the bin with product/device/tare/minimum/reason and its expected revision. Read the returned assignment/calibration revisions; do not assume their numbers. A new assignment clears stock to unknown until two fresh consistent samples establish a baseline.

In a separate terminal supply the **simulator's own** broker credentials (not the worker credentials), TLS configuration and host, then:

```powershell
.\.venv\Scripts\python -m simulator.producer --workspace lab --device SIM-01 --assignment-revision <returned-revision> --calibration-revision <saved-revision> --tare 100 --unit-mass 20 --quantity 20 --interval 1 --interactive
```

Commands: `quantity 15`, `quantity 5`, `quantity 0`, `quantity 20`, `error`, `overload`, `ok`, `pause`, `resume`, `quit`. Readings continue while waiting for input. `pause` stops publication to exercise later offline checks. `--count 100` sends a bounded stream; `--legacy` uses the documented French payload adapter with the required new identity fields. Each process has a fresh boot ID and increasing sequence. Publishing confirmation establishes broker delivery only, not committed stock. No deterministic noise/duplicate/reorder scenario CLI or firmware implementation is claimed; those cases have isolated unit coverage.

For a host worker use the worker's credentials and run `python -m backend.app.worker` or `python subscriber.py`. One dedicated worker is the supported deployment shape; use its stable client ID. The persistent QoS 1 subscription acknowledges only after ingest commits. Invalid messages are dropped with a safe log message; database failures disconnect without acknowledgement, then retry with bounded backoff. This follows the [Paho manual acknowledgement API](https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html). Broker queue limits and outages longer than retention can still lose delivery; restart/delivery guarantees require the deferred integration checks.

## Persistence and limits

Each workspace has one database write lock shared by HTTP mutations, ingestion and the liveness sweep. This intentionally favors clear ordering over parallel throughput. Message identity is unique by device/boot/sequence; PostgreSQL constraints provide a second deduplication guard. Retired boots and late samples are historical only. Current stock, measurement, movement and incident changes occur in one transaction. Reads use repeatable-read snapshots. API transaction dependencies finish before sending a success response, including commit failures.

Metadata lists and event history use deterministic SQL pagination; date ranges are bounded. Derived bin/device status filters and dashboard counts currently project all configuration rows for a workspace. This suits the project-scale implementation; it is not a large-fleet performance claim. Event history is bounded in SQL. Counts beyond signed 32-bit storage are rejected as overload. Invalid/offline samples retain last good stock. Contact freshness and valid-stock freshness are distinct.

Acknowledgement records actor/time once and never resolves an incident. Stock recovery resolves it; low-to-zero escalation keeps the same incident and acknowledgement. Assignment closes old incidents and creates no fake stock movement. Ledger/measurement tables reject updates and deletes through database triggers. Sessions store a token digest, expire after a configured lifetime, rotate at login and revoke on logout. Login attempts use persistent per-email and per-peer windows. The peer seen behind the frontend proxy is shared; production proxy/rate-limit configuration needs deployment review.

`GET /health` is process liveness. `/ready` returns 200 only when the expected migration and a recent subscribed worker heartbeat are present; otherwise 503. `/settings` reports safe database/broker/ingestion state and workspace-scoped last ingest time. No live check has confirmed these states here.

Remaining acceptance: fresh/upgrade migrations, PostgreSQL foreign keys/triggers and parallel transactions, rollback on real disconnection, real cookie/proxy flow, ACL rejection, MQTT redelivery/restarts/queue behavior, 100 committed messages, live frontend workflows, latency and physical calibration. P1 manual stock/CSV/reports remain deferred. [Test report](test-report.md) distinguishes authoring from acceptance; [changed files](backend-changes.md) provides review links.

## Local commits and gradual pushing

Commits are local and retain their real dates. Pushing two or three existing commits per day is technically possible: push a selected ancestor commit to the same remote branch, then advance that branch to later descendants on subsequent days. Ordinary `git push` publishes all unpublished ancestors of the selected tip; it does not automatically stop after three. Never publish a later stage before its dependencies. There is no scheduler or remote push in this task, and no artificial commit splitting or backdating is needed.
