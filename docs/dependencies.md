# Dependency verification

Checked 2026-11-27 using official version-specific PyPI JSON and `https://pypi.org/pypi/<package>/json` (current stable metadata), then pip resolver and clean hashed installation on Windows/Python 3.12.10. Sources and version-specific vulnerability results for all 31 locked packages are recorded in [evidence/dependency-audit.json](evidence/dependency-audit.json).

| Direct dependency | Previous | Selected stable | Rationale |
|---|---|---|---|
| FastAPI | 0.165.0 | 0.165.0 | keep current backend; PyPI latest matches |
| Pydantic | 2.14.4 | 2.14.4 | typed validation; matches existing and latest stable |
| Uvicorn | 0.54.0 | 0.54.0 | preserve API server; latest stable |
| paho-mqtt | >=2.0.0 | 2.2.0 | current stable, removes floating requirement |
| pytest | absent | 9.2.0 | automated isolated regression suite |
| httpx2 (tests only) | absent | 2.16.2 | preferred test transport for Starlette 1.10.0 |
| pip-tools | absent | 7.7.0 | explicit reproducible lock generation |
| Ruff | absent | 0.17.6 | formatter and static checks |

An initial exploratory httpx 0.29.0 installation produced Starlette's deprecation notice; switched dev input to the officially declared httpx2 transport and verified the clean environment has no old httpx package. No forced peer/runtime conflict bypass. Original standalone transitive backend pins are replaced by a dependency graph generated from the actual three runtime inputs; unused Uvicorn standard extras are excluded (base Uvicorn still serves the existing API). No application framework migration.

## Locks and reproduction

`backend/requirements.in` -> `backend/requirements.txt` (API); `requirements.in` -> `requirements.txt` (MQTT clients); `requirements-dev.in` -> `requirements-dev.txt` (development/test/tools plus both runtime sets). Exact versions and SHA-256 archive hashes cover transitive dependencies, including pip/setuptools required by pip-tools. Generate with pip-tools 7.7.0:

```powershell
.\.venv\Scripts\python -m piptools compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host --output-file backend/requirements.txt backend/requirements.in
.\.venv\Scripts\python -m piptools compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host --output-file requirements.txt requirements.in
.\.venv\Scripts\python -m piptools compile --allow-unsafe --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host --output-file requirements-dev.txt requirements-dev.in
```

Clean verification: `python -m venv .venv-verify`, then `.venv-verify/Scripts/python -m pip install --require-hashes -r requirements-dev.txt`. Passed; follow with pip check, test suite and Ruff. API Dockerfile now requires hashes too; Docker build is unrun because Docker is unavailable. Cross-platform runtime markers/wheels still require a Linux clean install in the container gate.

## Security and remaining pins

PyPI version-specific vulnerability metadata reports no listed advisories across the 31 locked versions at the check time. This is a limited advisory lookup, not a comprehensive security audit or a guarantee about future advisories. No dependency audit bypasses were used.

Host runtime Python 3.12.10, Node 22.16.0, pnpm 10.23.0 are observed tooling, **not claims of newest runtime versions**. Runtime update/patch selection and image digest pinning are still open at G1b. Existing mutable Python/Mosquitto Docker tags remain audited gaps until service stack work. No database major upgrade or volume mutation. No ORM/driver added until persistence design is implemented. Svelte/shadcn/Tailwind/Node dependency selection and frontend lock are pending G3; the requested default black/neutral style is documented but no generated preset/UI proof exists yet.

Official references: https://fastapi.tiangolo.com/advanced/testing-events/ ; https://fastapi.tiangolo.com/tutorial/security/first-steps/ ; https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html .
