# Frontend / backend contract v1 - draft 1

**Backend routes authored; service integration unverified.** Machine-readable wire source: [contracts/api-v1.openapi.json](../contracts/api-v1.openapi.json), generated from shared [wire models](../contracts/models.py) by `python -m contracts.build_contract`. Registered full backend API: [openapi.json](openapi.json). The frontend contract retains version `1.0.0-draft.1`; route implementation does not imply deployment or service acceptance. TypeScript DTOs remain generated from this schema. See [backend setup](backend-setup.md) for implementation and deferred checks.

## Transport and authentication

Same-origin browser `/api/v1/*` -> SvelteKit forwarding boundary -> FastAPI. Configure a private `SMARTSTOCK_API_ORIGIN` (default http://127.0.0.1:9000); it must be an HTTP(S) origin without path, query, userinfo or fragment. No domain logic, device credentials or admin-token injection in this proxy. API cannot be reached through client-selected upstreams. Network timeout: 8 seconds. No automatic retries for writes.

Backend owns password hashing, session store, expiry/revocation, rate limits, roles and tenant/workspace identity. `POST /auth/login` takes email/password; responds with Session and host-only HttpOnly `smartstock_session` cookie (Secure in deployment, SameSite=Lax, Path=/, no Domain). `/me` returns user plus per-session CSRF token. Unsafe methods require exact allowed Origin and X-CSRF-Token; validate session token server-side, compare safely and rotate on login. Logout revokes session and expires cookie, returns 204. Never use the old administrative bearer for ordinary users; never trust workspace/role from browser headers/body. No public registration/default production password. Login errors must not enumerate users. Only cookie requests, no localStorage credentials.

Every read/write scopes by authenticated workspace, including join targets, measurements, nested resource IDs and counts. Cross-workspace IDs return 404. Viewer reads; operator also acknowledges alerts; admin also creates/updates/archives/configures resources. UI role hiding is UX only; backend enforces all permissions. Sign-in and expired sessions route to `/login` with validated relative return URL. Preview identity exists only under an explicit development gate and is not authentication evidence.

## Responses and errors

New v1 successful reads/writes return direct typed resources, no status/data wrapper. Existing legacy routes retain their original wrapper. Lists return `{items,total,page,page_size}`. Default page 1 and size 20, maximum 100. Total is the count after filtering, not page length. Use deterministic sort (descending occurred/measured/opened time plus ID for events; ascending code/SKU plus ID for configuration lists). Page beyond last returns empty items with actual total. Search is case-insensitive and bounded to 160 characters. Unsupported enum, ID/date/page values and unknown query keys produce 422. Do not interpolate sort/filter strings into SQL.

Errors everywhere in v1 use `{error:{code,message,field_errors,request_id}}`. `field_errors` maps form names to safe messages. Never echo password/token/raw payload or internal SQL. Status 401 unauthenticated, 403 role/CSRF/Origin, 404 scoped missing, 409 duplicate/active-reference/stale-revision, 422 input, 429 rate limit (Retry-After), 503 unavailable. Existing FastAPI default 422 detail arrays require a v1 adapter. Propagate request ID for diagnostics. Frontend shows server field errors and actionable offline/retry states; last-known data is never relabeled current after failure.

## Endpoints and permissions

All paths below use `/api/v1`. The OpenAPI is the exact wire schema. JSON requests disallow unknown properties; finite numeric grams, integer counts, timezone-aware ISO 8601 UTC timestamps; unknown values are null, never fabricated zero. IDs are opaque non-secret strings.

| Method / path | Role | Result / rules |
|---|---|---|
| POST /auth/login | public + Origin/rate limit | Session + cookie; 200 |
| POST /auth/logout | session + CSRF | 204 + revoke/expire |
| GET /me | viewer | Session (user, workspace ID, CSRF) |
| GET /dashboard/overview | viewer | summary + bounded bins/alerts/movements/history in one consistent snapshot |
| GET /products | viewer | Page Product; search name/SKU/category, status active/archived/all |
| POST /products | admin | 201 Product; scoped case-insensitive unique SKU, positive unit mass |
| GET /products/{id} | viewer | Product with per-bin totals/freshness counts |
| PATCH /products/{id} | admin | Product; If-Match quoted revision required; full ProductWrite body |
| POST /products/{id}/archive | admin | Product; If-Match required, reject active assignment, preserve history |
| GET /locations | viewer | Page Location; search code/name |
| POST /locations | admin | 201 Location; scoped unique code |
| GET /locations/{id} | viewer | Location |
| GET /bins | viewer | Page Bin; search code/name/product, location_id, stock status |
| POST /bins | admin | 201 Bin; scoped unique code, owned location; initially unassigned/unknown |
| GET /bins/{id} | viewer | Bin with last-known quantity, quality, connectivity and revisions |
| POST /bins/{id}/assignment | admin | Bin; expected_revision, product/device, tare, min, reason; atomic new assignment revision |
| GET /devices | viewer | Page Device; search external ID/label, connectivity status |
| POST /devices | admin | 201 Device; scoped unique external ID, explicit hardware/simulator and sensor type |
| GET /devices/{id} | viewer | Device diagnostics; no invented RSSI/firmware/calibration |
| GET /movements | viewer | Page Movement; bin/product/from/to/search |
| GET /measurements | viewer | Page Measurement; bin/device/from/to; bounded history |
| GET /alerts | viewer | Page Alert; state active/resolved/all, bin/device/search |
| POST /alerts/{id}/acknowledge | operator | Alert; record actor/time once, no resolve or duplicate incident |
| GET /settings | viewer | workspace locale/timezone and safe actual service states |

The machine-readable schema declares applicable filters per endpoint, enum values for status/state and date-time formats for from/to. Product lists default to active products; alerts default to all states. Reject unsupported query names. All filters combine AND. from/to are UTC ISO 8601 strings, inclusive from/exclusive to, ordered; max measurement/event range 31 days, default last 24 h. Invalid ranges fail 422. Overview bounds: up to 6 bins, 5 active alerts, 6 movements and at most 48 time-ordered real samples for the selected default bin over 24 h. Summary counts cover the workspace, not these limited arrays. Expose bounded aggregates later instead of loading all history. Detail history fetches `/measurements?bin_id=...` with explicit page size, gaps and null quantity preserved.

## State and domain rules

- Product quantity null means no known assigned stock; quantity aggregates known active bins once, with unknown_bins/stale_bins separately. Display partial totals when either is nonzero. Archived product keeps historical joins. Unit mass changes while assigned fail 409 until guarded rebaseline workflow; never rewrite history.
- Bin stock_status, freshness and quality are independent. Offline/invalid never zeroes last good quantity. `measured_at` is the last valid measurement behind that quantity. Calibration can be verified only by actual saved evidence, not device registration or command submission. Unknown device/rssi/firmware remains null.
- Assignment checks workspace and active state for all IDs, unique active device/bin binding, valid calibration, nonnegative tare below capacity and expected bin revision. New immutable assignment snapshots product mass/tare/min/calibration and advances revision. Clears pending/accepted stock to unknown pending a fresh stable baseline, without movement from the old product. No physical tare command or fake calibration acknowledgement in this endpoint. Return 409 conflicts without any partial changes.
- Measurement, current stock, append-only movement and stock incident updates share one transaction. See [MQTT rules](mqtt-contract.md). Baseline/rebaseline delta and previous quantity are null; stock in/out signed delta reconstructs state. No user can edit historical movement records through this API.
- One active stock incident per bin; low equality then critical out escalation, recovery closes. Acknowledging an already acknowledged alert is idempotent and returns original acknowledgement; no state-resolution side effect. Resolved history retained.
- Device reporting default 1 s, stale after 3 intervals, offline after max(10 s, 5 intervals). Contact age and last valid measurement are distinct; quality can be fault while contact online. Source is server registry hardware/simulator, not wire trust.

## Concurrency, idempotency, live refresh

Products have positive integer revision. PATCH/archive require `If-Match: "<revision>"`; missing is 422, stale is 409 code stale_revision and unchanged data. Assignment uses body expected_revision. Atomic compare-and-update required, no silent rebasing. Retrying create forms is explicit after failure; disable duplicate submission. Stock operations/remote device commands are not in this draft and require their own persisted idempotency design if added. Alert acknowledgement is naturally idempotent.

Frontend polls only relevant reads at 1 s while document visible, with no overlapping requests, abort on navigation, exponential failure backoff up to 30 s. No polling in hidden tabs; refresh on return. Keep last good values and visibly mark disconnected/last known; do not zero-fill. Data source is fixed at server startup: normal mode never auto-falls back to preview after an error. Successful mutations refresh affected resources. Preview is deterministic manual UI data, not a synthetic MQTT experiment or a live sensor.

## Backend handoff / acceptance

1. Implement real PostgreSQL migrations/repositories/session store and authenticated broker. Preserve existing public legacy endpoints separately; no SQLite substitute for integration acceptance.
2. Implement all OpenAPI DTO fields, statuses and role/scoping rules. Check generated contract refs, fixtures and TypeScript drift in CI.
3. Test fresh+upgrade migrations, parallel duplicate messages, transaction rollback, mixed-workspace joins, If-Match conflicts and acknowledgement concurrency.
4. Run normal frontend against actual API (preview off), login/logout/CSRF/expiry, CRUD, assignment, real MQTT demo, history/alerts/restart. Error states must match the same envelope.
5. Close PRD T01-T16 only from observed service/browser/hardware evidence. Unit and dev-preview tests do not close persistence, security integration or physical accuracy gates.


## Backend authoring checkpoint

All endpoint rows above are registered in FastAPI and use the shared wire models. PostgreSQL repositories, migrations, cookie sessions, role/scoping guards and transactional ingestion are authored. The acceptance steps above remain unrun against services at the user's request. Isolated checks are recorded in test-report.md. Derived status/configuration aggregation currently favors project scale over large-fleet throughput, as documented in backend-setup.md.
