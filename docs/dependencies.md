# Dependency verification

## Backend additions - current checkpoint

Added exact Psycopg/binary 3.3.9 runtime pins and pglast 8.9 development-only SQL/PLpgSQL parsing. Versions and Windows wheels were verified using version-specific official PyPI metadata. Runtime and development transitive hash locks were regenerated; the updated lock installed successfully into the existing `.venv-verify`. No ORM or implicit schema creation is used. SQL migrations are versioned and checksum-verified. A direct PyPI wheel download for the local parser installation was SHA-256 checked against registry metadata after pip index timeouts; the committed lock retains all available distribution hashes. No package index credentials are committed.

Python container is pinned to the verified 3.12.16 patch/digest, preserving the tested 3.12 minor rather than changing interpreter major/minor during backend authoring. PostgreSQL 19.0-bookworm and Mosquitto 2.1.4-alpine exact tags and multi-platform registry digests are recorded in [backend-images.json](evidence/backend-images.json) and used in Compose. These are source/registry checks, not container builds or runtime compatibility proof. No existing database was upgraded. Linux installation/build, image execution and service integration remain unrun. Earlier dependency audits below are historical and do not cover the new packages.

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

## Frontend foundation - verified 2026-11-27

New frontend uses Node 26.13.1 LTS (official nodejs.org release index, downloaded Windows x64 archive verified against SHASUMS256.txt SHA-256 `e2edda75bfb089654705cf65a13b58933bfd5f57148e8ebda916f58a2474f1f7`), pnpm 12.23.0, SvelteKit 3.4.1, Svelte 5.59.2, Vite 8.4.0, Tailwind 4.3.5, shadcn-svelte 1.8.2, Bits UI 2.22.0 and adapter-node 6.0.6. Sources/engine/peer metadata for all 24 direct packages are in [frontend-dependencies.json](evidence/frontend-dependencies.json). Exact pins and pnpm lock are committed. Tested portable toolchain lives under ignored .tools; no system runtime was changed. `.node-version`, engines and packageManager declare the required versions.

TypeScript latest 7.0.2 lacks SvelteKit's required JS compiler API and fails startup; selected 6.0.3, the highest stable 6 release in npm metadata, as required by Kit's peer range. Fixed the incompatibility rather than suppressing peer checks. Kit 3 uses #lib package imports with explicit .js/index.js specifiers and declared private variables through src/env.ts and $app/env/private. Svelte check and production build pass with these APIs.

Official CLI initialized Vega (classic shadcn style), baseColor neutral, Lucide icons, local Inter font, default menu color and generated light/dark neutral CSS. Primary is `oklch(0.205 0 0)` in light mode, not Mist. Needed official UI components are generated under frontend/src/lib/components/ui. Application CSS composes layout without overriding generated palette tokens. CLI invocations are recorded in frontend/README.md.

pnpm audit reports 0 advisories at all severities at this check; snapshot [frontend-audit.json](evidence/frontend-audit.json), not a future guarantee. pnpm 12 automatically recorded an age-policy exception for the verified current stable @lucide/svelte 1.82.0 release in its workspace file; no force install/peer bypass was used. Production and locked clean install checks are recorded in the test report. Container runtime/image work remains a separate incomplete gate.
