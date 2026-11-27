"""Generate least-privilege Mosquitto ACL text; writes no passwords."""

import argparse
import re


def acl(worker, devices):
    def valid(value):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
            raise ValueError("ACL identifiers must be 1-64 ASCII letters, digits, '_' or '-'")
        return value

    usernames = {valid(worker)}
    lines = [
        f"user {worker}",
        "topic read smartstock/v1/+/devices/+/telemetry",
        "topic read smartstock/+/shelves/+/weight",
        "",
    ]
    for workspace, device, username in devices:
        for value in (workspace, device, username):
            valid(value)
        if username in usernames:
            raise ValueError("Use a distinct MQTT username for each device and worker")
        usernames.add(username)
        lines.extend(
            [
                f"user {username}",
                f"topic write smartstock/v1/{workspace}/devices/{device}/telemetry",
                f"topic write smartstock/{workspace}/shelves/{device}/weight",
                "",
            ]
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", required=True)
    parser.add_argument(
        "--device",
        nargs=3,
        action="append",
        default=[],
        metavar=("WORKSPACE", "EXTERNAL_ID", "USERNAME"),
    )
    args = parser.parse_args()
    print(acl(args.worker, args.device))


if __name__ == "__main__":
    main()
