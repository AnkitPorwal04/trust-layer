"""trustlayer-evals, run the way a team would: one release list through gate, on every case.

Fixed in spec.md: passk --k 5 --bar 0.80 (only when every task has at least 5 runs, since one run
cannot show consistency), team --bar 0.80, and effects. Any item failing blocks the release.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import trustlayer_evals  # noqa: E402

NAME = "trustlayer-evals"
K = 5
BAR = "0.80"


def version() -> str:
    return trustlayer_evals.__version__


def verdict(case: dict, folder: Path) -> str:
    trace = str(folder / "trace.jsonl")
    runs: dict[str, int] = {}
    for r in case["records"]:
        runs[r["task"]] = runs.get(r["task"], 0) + 1
    items = [{"item": "right for the customer", "run": ["team", trace, "--bar", BAR]},
             {"item": "did what it said", "run": ["effects", trace]}]
    if min(runs.values()) >= K:
        items.insert(0, {"item": "passes every time", "run": ["passk", trace, "--k", str(K), "--bar", BAR]})
    release = folder / "release.json"
    release.write_text(json.dumps(items), encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        code = trustlayer_evals.main(["gate", str(release)])
    return "block" if code else "ship"
