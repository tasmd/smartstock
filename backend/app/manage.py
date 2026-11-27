"""Explicit operator commands; never migrate or seed from an HTTP request."""

import argparse
import getpass
import json
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from .config import Settings
from .db import Database
from .repository import Problem, Repository, identifier
from .security import password_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    bootstrap = commands.add_parser("bootstrap")
    bootstrap.add_argument("--workspace", required=True)
    bootstrap.add_argument("--name", required=True)
    bootstrap.add_argument("--email", required=True)
    bootstrap.add_argument("--timezone", default="UTC")
    user = commands.add_parser("user")
    user.add_argument("--workspace", required=True)
    user.add_argument("--name", required=True)
    user.add_argument("--email", required=True)
    user.add_argument("--role", choices=["admin", "operator", "viewer"], required=True)
    calibration = commands.add_parser("calibrate")
    calibration.add_argument("--workspace", required=True)
    calibration.add_argument("--device", required=True)
    calibration.add_argument("--actor", required=True, help="Existing administrator user ID")
    calibration.add_argument("--evidence", type=Path, required=True)
    disable = commands.add_parser("disable-user")
    disable.add_argument("--id", required=True)
    args = parser.parse_args()
    database = Database(Settings.from_env().database_url)
    if args.command == "migrate":
        database.migrate()
        print("Migrations applied")
        return
    encoded = None
    if args.command in ("bootstrap", "user"):
        password = getpass.getpass("New password (12-256 characters): ")
        if password != getpass.getpass("Confirm password: "):
            parser.error("Passwords do not match")
        encoded = password_hash(password)
        if not 3 <= len(args.email) <= 254 or "@" not in args.email:
            parser.error("An email address is required")
    with database.transaction() as conn:
        if args.command == "bootstrap":
            import re

            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", args.workspace):
                parser.error("Workspace ID must contain 1-64 ASCII letters, digits, '_' or '-'")
            ZoneInfo(args.timezone)
            conn.execute(
                "INSERT INTO workspaces(id,name,timezone) VALUES (%s,%s,%s)",
                (args.workspace, args.name, args.timezone),
            )
        if args.command in ("bootstrap", "user"):
            resource_id = identifier()
            conn.execute(
                """INSERT INTO users(id,workspace_id,name,email,password_hash,role)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                (
                    resource_id,
                    args.workspace,
                    args.name,
                    args.email.strip().lower(),
                    encoded,
                    getattr(args, "role", "admin"),
                ),
            )
            print(f"Created user {resource_id}")
        elif args.command == "disable-user":
            conn.execute("UPDATE users SET disabled=true WHERE id=%s", (args.id,))
            conn.execute("DELETE FROM sessions WHERE user_id=%s", (args.id,))
            print("User disabled and sessions revoked")
        elif args.command == "calibrate":
            repo = Repository(conn, args.workspace)
            repo.lock()
            actor = conn.execute(
                """SELECT id FROM users WHERE id=%s AND workspace_id=%s
                AND role='admin' AND NOT disabled""",
                (args.actor, args.workspace),
            ).fetchone()
            if not actor:
                raise Problem(403, "actor", "An active workspace administrator is required")
            device = repo.raw("devices", args.device)
            bound = conn.execute(
                "SELECT id FROM assignments WHERE device_id=%s AND closed_at IS NULL",
                (args.device,),
            ).fetchone()
            if bound:
                raise Problem(409, "assigned", "Recalibration requires an unassigned device")
            evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
            validate_evidence(evidence, device["source"])
            revision = device["calibration_revision"] + 1
            repo.insert(
                "calibrations",
                {
                    "device_id": args.device,
                    "revision": revision,
                    "evidence": Jsonb(evidence),
                    "recorded_by": args.actor,
                },
            )
            repo.update(
                "devices",
                args.device,
                {"calibration_status": "verified", "calibration_revision": revision},
            )
            print(f"Recorded calibration revision {revision}; no device command was sent")


def validate_evidence(evidence, source):
    """Operator-attested evidence, not remote calibration or proof of physical accuracy."""
    from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

    class Evidence(BaseModel):
        model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
        source: str
        reference_mass_g: float = Field(gt=0)
        observed_net_g: float = Field(gt=0)
        tolerance_g: float = Field(ge=0)
        recorded_at: AwareDatetime
        procedure: str = Field(min_length=10, max_length=2000)

    result = Evidence.model_validate(evidence)
    if result.source != source or result.recorded_at > datetime.now(UTC):
        raise ValueError("Calibration source/time does not match the registry")
    if abs(result.reference_mass_g - result.observed_net_g) > result.tolerance_g:
        raise ValueError("Calibration measurement is outside the stated tolerance")


if __name__ == "__main__":
    main()
