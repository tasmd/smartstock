# Test report - 2026-11-27

## G0 baseline

Baseline commit `2054e0637bf2d746b54f45a79720a2f05c96a0d9`: isolated original backend installation passed; all four original Python files parsed. An in-process ASGI check confirmed health 200 and arbitrary bearer activation 200. No original unit suite. Docker/PostgreSQL/Mosquitto unavailable.

## G1a secured compatibility API

Clean `.venv-verify` created with Python 3.12.10, then installed with `python -m pip install --require-hashes -r requirements-dev.txt`: pass. `pip check`: no broken requirements. `python -m pytest tests/unit/test_api.py`: **26 passed**, no warnings in clean environment. Ruff check and format check of API/config/test files passed.

Tests cover original health/envelope, truthful 503 readiness, disabled-by-default administration, arbitrary/malformed/missing credential rejection, valid admin activation, no credential storage/response leakage, tenant ID constraints, config shape/size bounds and isolated app state. This is a compatibility-hook security slice, not completed role/session/tenant authorization across inventory resources (those resources do not exist yet).

## Open acceptance gates

T01 PostgreSQL/Compose startup, T02 catalog, T03 assignment persistence, T06 concurrent DB deduplication, T07 incident persistence, T08 acknowledgement, T09 liveness, T10 durable 100-message test, T11 service restart, T12 full auth/device isolation, T13 browser end-to-end, T14 UI states, T15 P1 workflows and T16 hardware: **not run / not implemented**, not passed. T04/T05 pure measurement work is tracked separately as it lands; no broker, database or hardware proof follows from unit tests.
