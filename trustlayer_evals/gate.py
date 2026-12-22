"""Every check on one list (edition 23)."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path

from .common import BadInput


def main(argv: list[str]) -> int:
    """The command line, imported here because it imports this module."""
    from .cli import main as cli_main
    return cli_main(argv)


def cmd_gate(args) -> int:
    """The list is JSON: [{"item": "judge agrees", "run": ["judge", "labels.csv"]}, ...].
    An item that cannot run counts as failed. A missing log is never a pass."""
    try:
        items = json.loads(Path(args.list).read_text(encoding="utf-8"))
        pairs = [(i["item"], [str(x) for x in i["run"]]) for i in items]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise BadInput(f"cannot read the checklist {args.list}: {err}") from None
    if not pairs:
        raise BadInput(f"{args.list} has no items")
    stopped = []
    for item, run in pairs:
        if not run or run[0] == "gate":
            raise BadInput(f"{item}: run must name a check, and not gate itself")
        quiet = io.StringIO()
        try:
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                code = main([*run, "--gate"])
        except SystemExit:
            code = 2
        word = {0: "ok", 1: "FAIL"}.get(code, "DID NOT RUN")
        print(f"{word:<12} {item}")
        if code:
            stopped.append(item)
    print(f"{len(pairs) - len(stopped)} of {len(pairs)} ok   verdict: {'STOP THE LAUNCH' if stopped else 'CLEAR TO SHIP'}")
    return 1 if stopped else 0
