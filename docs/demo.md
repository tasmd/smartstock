# Demo status and launch instructions

A full inventory demo is not available at this checkpoint. There is no dashboard login, seed database, broker-backed persisted stock or connected hardware. Do not present original simulator terminal output as a completed backend/UI demonstration.

## Verified available demo

Follow [README](../README.md) for the hashed environment install, 104 tests and API launch on loopback port 9000. Visit `/health` and `/docs`; `/ready` is intentionally 503. Optional local administrator compatibility activation uses your own generated `SMARTSTOCK_ADMIN_TOKEN`; no default password/token is provided. No seed command or fake demo data is shipped.

## Required next vertical slice

The future end-to-end demo remains PRD section 13: create 50 g product, 100 g tare bin and min 3; register simulator separately from hardware; publish gross 600/250/100/350 g with valid IDs/revisions and stable samples; verify 10/3/0/5 stock, baseline and -7/-3/+5 ledger, one low/out/recovered incident, acknowledgement, offline/last-known behavior and restart persistence. Run real broker/PostgreSQL/browser validation before documenting launch/seed/publish commands as working.

Physical accuracy, acquisition calibration and <2 s removal-to-persisted-alert require team hardware testing. Pure unit tests and broker loopback cannot establish them. The actual sensor remains unconfirmed (FSR vs HX711/load cell).
