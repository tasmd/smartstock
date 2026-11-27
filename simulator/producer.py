"""Continuous versioned MQTT simulator. No stock API writes or hardware claims."""

import argparse
import json
import threading
import time
from datetime import UTC, datetime
from uuid import uuid4

from backend.app.domain.telemetry import Telemetry
from backend.app.mqtt import BrokerSettings


def sample(
    *,
    workspace,
    device,
    boot,
    sequence,
    quantity,
    tare,
    unit_mass,
    assignment_revision,
    calibration_revision,
    status="ok",
    now=None,
    legacy=False,
):
    now = now or datetime.now(UTC)
    canonical = Telemetry(
        schema_version=1,
        tenant_id=workspace,
        device_id=device,
        boot_id=boot,
        sequence=sequence,
        measured_at=now,
        weight_basis="gross",
        gross_weight_g=tare + quantity * unit_mass,
        net_weight_g=quantity * unit_mass,
        assignment_revision=assignment_revision,
        calibration_revision=calibration_revision,
        status=status,
    )
    if not legacy:
        return (
            f"smartstock/v1/{workspace}/devices/{device}/telemetry",
            canonical.model_dump_json(),
        )
    return (
        f"smartstock/{workspace}/shelves/{device}/weight",
        json.dumps(
            {
                "tenant_id": workspace,
                "capteur_id": device,
                "boot_id": boot,
                "sequence": sequence,
                "timestamp": now.isoformat(),
                "poids_brut": canonical.gross_weight_g,
                "poids_net": canonical.net_weight_g,
                "tare": tare,
                "unite": "g",
                "status": status,
                "assignment_revision": assignment_revision,
                "calibration_revision": calibration_revision,
            }
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument(
        "--device", required=True, help="Registry external_id, source must be simulator"
    )
    parser.add_argument("--assignment-revision", type=int, required=True)
    parser.add_argument("--calibration-revision", type=int, required=True)
    parser.add_argument("--tare", type=float, default=100)
    parser.add_argument("--unit-mass", type=float, default=20)
    parser.add_argument("--quantity", type=int, default=20)
    parser.add_argument("--interval", type=float, default=1)
    parser.add_argument("--count", type=int, default=0, help="0 runs until stopped")
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    if not (
        args.quantity >= 0
        and args.tare >= 0
        and args.unit_mass > 0
        and 0.1 <= args.interval <= 3600
        and args.count >= 0
    ):
        parser.error("Invalid quantity, mass, count or interval")
    settings = BrokerSettings.from_env()
    boot = uuid4().hex
    client = settings.client(f"simulator-{boot}")
    stop = threading.Event()
    state = {"quantity": args.quantity, "status": "ok", "paused": False}
    lock = threading.Lock()

    def commands():
        print("Commands: quantity N, error, overload, ok, pause, resume, quit")
        while not stop.is_set():
            try:
                parts = input().strip().split()
            except EOFError:
                return
            with lock:
                if parts == ["quit"]:
                    stop.set()
                elif len(parts) == 2 and parts[0] == "quantity" and parts[1].isdigit():
                    state["quantity"] = int(parts[1])
                elif parts in (["ok"], ["error"], ["overload"]):
                    state["status"] = "sensor_error" if parts == ["error"] else parts[0]
                elif parts in (["pause"], ["resume"]):
                    state["paused"] = parts == ["pause"]
                else:
                    print("Unknown command")

    if args.interactive:
        threading.Thread(target=commands, daemon=True).start()
    client.connect(settings.host, settings.port, keepalive=60)
    client.loop_start()
    sequence = 0
    try:
        while not stop.is_set() and (not args.count or sequence < args.count):
            started = time.monotonic()
            with lock:
                current = dict(state)
            if not current["paused"]:
                topic, payload = sample(
                    workspace=args.workspace,
                    device=args.device,
                    boot=boot,
                    sequence=sequence,
                    quantity=current["quantity"],
                    tare=args.tare,
                    unit_mass=args.unit_mass,
                    assignment_revision=args.assignment_revision,
                    calibration_revision=args.calibration_revision,
                    status=current["status"],
                    legacy=args.legacy,
                )
                delivery = client.publish(topic, payload, qos=1, retain=False)
                delivery.wait_for_publish(timeout=10)
                if not delivery.is_published():
                    raise RuntimeError("Broker did not confirm delivery; no persistence claim")
                print(f"SIMULATOR boot={boot} sequence={sequence} quantity={current['quantity']}")
                sequence += 1
            stop.wait(max(0, args.interval - (time.monotonic() - started)))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
