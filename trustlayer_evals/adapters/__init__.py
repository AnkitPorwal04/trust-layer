"""Turn logs a team already has into a Trust Layer trace (spec/trace-v1.md).

Each adapter writes a new file and never overwrites one. Run trace validate on what it writes.
"""
from __future__ import annotations

import json
import sys

from ..common import BadInput
from ..trace import read_trace
from .jsonl import jsonl_events, parse_maps
from .otel import otel_events


def cmd_adapt(args) -> int:
    if args.source == "otel":
        events = otel_events(args.file, tuple(args.final_tool or ()))
    else:
        events = jsonl_events(args.file, parse_maps(args.map or []), args.type)
    try:
        out = open(args.out, "x", encoding="utf-8")
    except FileExistsError:
        raise BadInput(f"{args.out} already exists. Choose a new name; adapt never overwrites a file") from None
    except OSError as err:
        raise BadInput(f"cannot write {args.out}: {err.strerror}") from None
    with out:
        out.write(json.dumps({"type": "meta", "format": "trustlayer-trace", "version": 1}) + "\n")
        for e in events:
            out.write(json.dumps(e, ensure_ascii=False) + "\n")
    _, errors, _ = read_trace(args.out)
    print(f"trustlayer-evals: wrote {len(events)} events to {args.out}", file=sys.stderr)
    if errors:
        print(f"trustlayer-evals: {len(errors)} of them break the format. Run: trustlayer-evals trace validate {args.out}",
              file=sys.stderr)
        return 2
    return 0


__all__ = ["cmd_adapt", "jsonl_events", "otel_events", "parse_maps"]
