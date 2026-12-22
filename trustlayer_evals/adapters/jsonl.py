"""Any JSON-lines log to a Trust Layer trace, by renaming keys.

--map old=new renames a key on every line, for example --map case_id=task --map ok=passed.
--type outcome sets the type on lines that have none.
Lines that are not JSON objects are an error with their line number, so nothing is dropped quietly.
"""
from __future__ import annotations

import json

from ..common import BadInput


def parse_maps(pairs: list[str]) -> dict[str, str]:
    out = {}
    for p in pairs:
        old, sep, new = p.partition("=")
        if not sep or not old or not new:
            raise BadInput(f"--map takes old=new, got {p!r}")
        out[old] = new
    return out


def jsonl_events(path: str, renames: dict[str, str], kind: str | None = None) -> list[dict]:
    try:
        f = open(path, encoding="utf-8-sig")
    except OSError as err:
        raise BadInput(f"cannot open {path}: {err.strerror}") from None
    events = []
    with f:
        for n, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                e = json.loads(line)
            except ValueError:
                raise BadInput(f"{path}, line {n}: not valid JSON") from None
            if not isinstance(e, dict):
                raise BadInput(f"{path}, line {n}: each line must be one JSON object")
            e = {renames.get(k, k): v for k, v in e.items()}
            if kind and "type" not in e:
                e["type"] = kind
            events.append(e)
    if not events:
        raise BadInput(f"{path} has no lines")
    return events
