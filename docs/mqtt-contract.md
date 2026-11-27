# MQTT and measurement contract - G2a

This is a tested normalization/calculation boundary, **not deployed ingestion**. `subscriber.py` is still the original forwarding bridge and is not wired to these modules. No telemetry API accepts or persists stock yet. Never turn successful parsing into a durable acknowledgement.

## Existing wire and migration

Preserve topic `smartstock/{tenant_id}/shelves/{capteur_id}/weight`. Existing interactive simulator emits `tenant_id`, `capteur_id`, `poids_brut`, `poids_net`, `tare`, `unite` (g), `adc_raw`, `status`, `timestamp`. Its readings are simulated and action-driven; ADC values are synthetic, not calibration evidence.

The explicit legacy adapter in `backend/app/domain/telemetry.py` maps net grams directly to canonical net basis. The registry's tare is used for gross/net consistency, never subtracted again from net. Legacy payloads must additionally supply `boot_id`, nonnegative `sequence`, `calibration_revision`, `assignment_revision`. They must declare `unite: g`. No identity is synthesized from second-resolution timestamps, hashes or arrival order. The original producer lacks these new fields and **does not yet qualify for authoritative ingestion**; coordinate a producer/worker update at G2b. Existing team scripts remain intact.

## Canonical v1 (tenant scoped)

Topic: `smartstock/v1/{tenant_id}/devices/{device_id}/telemetry`.

```json
{
  "schema_version": 1,
  "tenant_id": "company_alpha",
  "device_id": "SHELF-ESP32-01",
  "boot_id": "boot-1",
  "sequence": 42,
  "measured_at": "2026-11-27T18:00:00Z",
  "weight_basis": "gross",
  "gross_weight_g": 600,
  "calibration_revision": 1,
  "assignment_revision": 2,
  "status": "ok"
}
```

- Identity is bounded ASCII; boot ID changes on each producer boot/session. Sequence is a strict integer 0..2^63-1, never bool/string. Revisions are strict positive 32-bit integers.
- `schema_version` must be integer 1. Status is `ok`, `sensor_error` or `overload`; basis `gross` or `net`. Successful readings require the selected weight field. Errors may omit weight; never invent zero.
- Mass fields must be finite JSON numbers (no strings/bools), bounded to +/-1 billion grams for wire validation; actual sensor capacity and negative tolerance are stricter domain checks. Raw ADC is not mass.
- ISO 8601 string timestamps require timezone. Store measured and received times independently; reject clocks more than 30 seconds ahead. Old messages may be historical; their lateness/current-state eligibility is a later transactional concern.
- Maximum 8 KiB UTF-8 JSON object. Reject malformed JSON, duplicate keys, non-finite literals, unsupported schema/fields, missing identity, wrong topic/payload identity and old configuration revisions. Retained telemetry is rejected for current-stock advancement.
- Caller supplies `AssignmentIdentity` from an authenticated active registry lookup. It must NOT derive this context from untrusted payload fields. Parser matching alone does not establish broker/device authorization.

## Stock candidate and stability

`backend/app/domain/measurement.py` uses finite Decimal configuration and masses. Convert parsed wire masses with `Decimal(str(value))`; store canonical values in fixed-decimal DB columns when persistence lands. Positive unit mass, nonnegative tare, gross capacity greater than tare and nonnegative integer minimum are required. Calibration status must be explicit; hardware source/calibration claims come from trusted registry records, never an incoming `status: ok`.

Gross basis subtracts configured tare once; net basis uses net directly. If both are supplied, disagreement above 0.01 g is invalid by default. Over-capacity, uncalibrated, sensor fault, negative beyond tolerance and residual noise yield no candidate. Negative tolerance defaults to 0.1 unit mass; small negative noise clamps to zero. Round-half-up is explicit; residual must be <=0.25 unit mass. Defaults are simulation policies pending physical tuning.

Two distinct, ordered, valid consecutive samples with the same candidate establish a stable estimate. Invalid/noisy readings reset the pending candidate and retain the last accepted quantity. Reset the entire stability state on assignment/calibration change; next estimate is a baseline, never a fake receipt. Minimum equality is low, zero is out, quantity above minimum normal, unknown remains unknown.

## Transactional implementation (service checks unrun)

Authenticate broker connections with per-device topic ACL; registry must bind the device to workspace/bin/current revisions and source (`hardware` or `simulator`). Unique DB constraint on device/boot/sequence; lock bin/assignment state, check ordering and configuration, record measurement, advance stability, append movement and update incident atomically. Call `advance_stability` only for distinct ordered samples: duplicate delivery must not count as the second stability sample. Persist first stable baseline and subsequent deltas (-7, -3, +5 for the PRD flow). Keep one active stock incident, escalate low->out, resolve on recovery; acknowledgement is separate.

Clock/reboot ordering, concurrent deduplication, transaction rollback, old boot replay, authenticated broker ACL, QoS/durable acknowledgement, reconnect backpressure and device liveness are G1b/G2b work. The current pure functions make no guarantees about them. At 1 Hz the two-sample policy may exceed the physical <2 s target; measure sensor+broker+database latency before tuning or claiming that target.


## Backend implementation checkpoint

`backend/app/ingestion.py` implements the transaction above with a workspace row lock, unique device/boot/sequence constraint, persistent retired boots and revision gates. `backend/app/domain/ingest.py` isolates ordering/stability transitions; `backend/app/worker.py` subscribes at QoS 1 using manual acknowledgement after commit, durable client identity, retry backoff and heartbeat/sweep. `simulator/producer.py` continuously emits canonical or adapted legacy messages with explicit IDs and revisions. The old subscriber entrypoint launches this worker rather than HTTP forwarding. Per-device ACL generation and authenticated local broker configuration are authored. Counts larger than signed 32-bit persistence capacity are treated as overload.

Older paragraphs describing these as future work record the original rule-only checkpoint. They are now authored, with isolated unit coverage, but PostgreSQL concurrency/delivery/restart and physical checks remain unrun by explicit user direction. Broker acknowledgement alone does not demonstrate database persistence. See backend-setup.md and test-report.md.
