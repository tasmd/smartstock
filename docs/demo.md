# Demo status and launch instructions

A full live inventory demo has not been executed. Backend code is now authored; the unrun real-account/simulator procedure is in [backend-setup.md](backend-setup.md). The frontend can now be demonstrated without PostgreSQL or MQTT using the explicit development preview; it has no durable or physical acceptance claims.

## Verified frontend preview workflow

1. From repository root run `.\scripts\frontend.ps1 dev:preview` (this checkout has the verified portable Node/pnpm); on a fresh checkout follow frontend/README.md for pinned tool installation.
2. Open http://127.0.0.1:5173/login. Use the displayed preview credentials. Confirm the visible sample-data/reset banner.
3. Explore overview, inventory, bins and device details. Compare zero stock, unknown/unassigned stock, uncalibrated readings and offline last-known quantities. Inspect source badges and recorded fixture history.
4. Create a product with positive unit mass; verify unassigned quantity stays unknown. Duplicate SKU or invalid mass is rejected. Edit metadata and archive an unassigned product; historical references prevent unsafe archive.
5. Create a location and unassigned bin. Register a device and see never-seen/uncalibrated state rather than fabricated measurements.
6. Acknowledge an alert; its active condition remains open. Configure an existing verified simulated bin assignment with a required reason; quantity waits for a new baseline and no fake ledger delta appears.
7. Switch theme, test mobile navigation and filter/search history. Sign out and confirm protected routes return to sign-in.

All writes are process-local preview data, reset when the preview server stops. No samples are published to MQTT. Normal/production mode still needs the real backend contract and has no sample fallback. Screenshots under docs/evidence/screenshots are from this explicitly labeled preview, not hardware or production.

## Required next vertical slice

The future end-to-end demo remains PRD section 13: create 50 g product, 100 g tare bin and min 3; register simulator separately from hardware; publish gross 600/250/100/350 g with valid IDs/revisions and stable samples; verify 10/3/0/5 stock, baseline and -7/-3/+5 ledger, one low/out/recovered incident, acknowledgement, offline/last-known behavior and restart persistence. Run real broker/PostgreSQL/browser validation before documenting launch/seed/publish commands as working.

Physical accuracy, acquisition calibration and <2 s removal-to-persisted-alert require team hardware testing. Pure unit tests and broker loopback cannot establish them. The actual sensor remains unconfirmed (FSR vs HX711/load cell).
