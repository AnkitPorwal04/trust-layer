"""Optional, opt-in usage sharing. Separate from the checks on purpose.

The checks (check.py and the editions) never send anything, whether this is on or off.
This file is the only thing in the repository that can make a network request, and it
does so only when you have turned sharing on and you run it yourself.

  python3 telemetry.py status      what is shared, and whether it is on (off by default)
  python3 telemetry.py enable      turn sharing on (asks you to confirm)
  python3 telemetry.py disable     turn it off and forget the install id
  python3 telemetry.py send check=passk   send one anonymous event, only if enabled

What it sends, and nothing else:
  - a random install id made on this machine (not derived from anything about you)
  - the tool version, the Python major.minor, and the operating system family
  - the name of the check, and the time
It never sends your file paths, your numbers, your results, your user name, your IP on
purpose, or anything that identifies you or your work.

Where it goes: the URL in the TRUSTLAYER_ANALYTICS_URL environment variable. There is
no default, so with no URL set it prints the event and sends nothing.

Switches that always win:
  DO_NOT_TRACK=1          sharing is off, even if you enabled it (honored first)
  TRUSTLAYER_ANALYTICS=0  off     TRUSTLAYER_ANALYTICS=1 on, for this run only

Privacy and the lawful basis are described in TELEMETRY.md. In short: this is consent
based. It is off until you turn it on, it carries no personal data, and you can turn it
off and delete the record at any time.
"""
from __future__ import annotations

import json
import os
import platform
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

VERSION = "0.5.0"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "trust-layer" / "analytics.json"
ENDPOINT = os.environ.get("TRUSTLAYER_ANALYTICS_URL", "")


def load() -> dict:
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def enabled() -> bool:
    if os.environ.get("DO_NOT_TRACK", "") in ("1", "true", "yes"):
        return False
    override = os.environ.get("TRUSTLAYER_ANALYTICS", "")
    if override in ("0", "false", "no"):
        return False
    if override in ("1", "true", "yes"):
        return True
    return bool(load().get("enabled"))


def install_id() -> str:
    data = load()
    if not data.get("install_id"):
        data["install_id"] = uuid.uuid4().hex       # random, not derived from the machine or the user
        data.setdefault("enabled", False)
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data["install_id"]


def event(check: str) -> dict:
    return {"event": "check", "check": check, "version": VERSION,
            "python": f"{sys.version_info.major}.{sys.version_info.minor}",
            "os": platform.system() or "unknown", "install_id": install_id(),
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def cmd_status() -> int:
    print(f"sharing is {'ON' if enabled() else 'off'} (off by default)")
    print(f"config file: {CONFIG}")
    print(f"endpoint: {ENDPOINT or 'none set, so nothing would be sent'}")
    if os.environ.get("DO_NOT_TRACK"):
        print("DO_NOT_TRACK is set, so sharing stays off whatever the config says")
    print("\nAn event looks exactly like this, and never more:")
    print(json.dumps(event("passk"), indent=1))
    return 0


def cmd_enable() -> int:
    print("Sharing sends the anonymous event shown by `python3 telemetry.py status`, nothing else.")
    print("It carries no personal data and you can turn it off any time with `disable`.")
    answer = input("Turn sharing on? [y/N] ").strip().lower()
    if answer not in ("y", "yes"):
        print("Left off.")
        return 0
    data = load()
    data["enabled"] = True
    data.setdefault("install_id", uuid.uuid4().hex)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print("Sharing is on. Turn it off with: python3 telemetry.py disable")
    return 0


def cmd_disable() -> int:
    try:
        CONFIG.unlink()
    except FileNotFoundError:
        pass
    print("Sharing is off and the install id is deleted.")
    return 0


def cmd_send(check: str) -> int:
    if not enabled():
        print("sharing is off, nothing sent")
        return 0
    payload = event(check)
    if not ENDPOINT:
        print("no TRUSTLAYER_ANALYTICS_URL set, so nothing was sent. The event would have been:")
        print(json.dumps(payload))
        return 0
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": f"trust-layer/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            print(f"sent, {resp.status}")
    except (urllib.error.URLError, OSError) as err:
        print(f"could not send (ignored): {err}")      # sharing never interrupts anything
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] not in ("status", "enable", "disable", "send"):
        print(__doc__)
        return 0 if args and args[0] in ("-h", "--help") else 2
    if args[0] == "status":
        return cmd_status()
    if args[0] == "enable":
        return cmd_enable()
    if args[0] == "disable":
        return cmd_disable()
    check = next((a.split("=", 1)[1] for a in args[1:] if a.startswith("check=")), "unknown")
    return cmd_send(check)


if __name__ == "__main__":
    sys.exit(main())
