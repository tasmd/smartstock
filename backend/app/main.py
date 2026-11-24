import time
from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="SmartStock Agent")

# Temporary storage for activated tenants, this will be replaced by a postgreSQL database once implemented.
etat_par_tenant: dict[str, dict] = {}

demarre_le = time.time()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "data": {
            "uptime_seconds": int(time.time() - demarre_le)
        },
        "error": None
    }


@app.post("/tenant/activate")
def activate(
    body: dict,
    authorization: str = Header(None, alias="Authorization"),
    x_tenant_id: str = Header(None, alias="X-Tenant-Id")
):
    # 1. Check tenant identification
    if not x_tenant_id:
        raise HTTPException(
            status_code=400,
            detail="X-Tenant-Id manquant"
        )

    # 2. Check authorization
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authorization Bearer token manquant ou invalide"
        )

    # 3. Extract the API key
    tenant_api_key = authorization.removeprefix("Bearer ").strip()

    # 4. Retrieve the tenant configuration
    config = body.get("config", {})

    if not isinstance(config, dict):
        raise HTTPException(
            status_code=422,
            detail="La configuration doit être un objet JSON"
        )

    # 5. Activate and register the tenant
    etat_par_tenant[x_tenant_id] = {
        "tenant_api_key": tenant_api_key,
        "config": config,
        "derniere_mesure": None
    }

    # 6. Return the activation result
    return {
        "status": "ok",
        "data": {
            "activated": True
        },
        "error": None
    }

# note that "seuil_alerte" is removed for now (see agent exemple activate() function)
#  it is related to our real sensor measurements and will be added later , don't forget it
# also see about "derniere_mesure".



