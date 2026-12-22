"""Run every wrapper on every case and score it by the rules in bench/spec.md.

  python3 bench/harness.py --out ~/bench-results [--seeds 10] [--wrappers DIR ...]

A wrapper is a .py file with NAME, version() and verdict(case, folder) -> "block" or "ship".
It raises NotBuilt (any exception class with that name) when the tool has no built-in way to
look at this kind of evidence. Results are written as one JSON file and are never inside the repo.
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import platform
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import scenarios  # noqa: E402

SPEC_VERSION = 1
OUTCOMES = ("caught", "missed", "false_alarm", "clean_pass", "not_built", "error")


def load_wrappers(folders: list[Path]) -> list:
    out = []
    for folder in folders:
        for path in sorted(folder.glob("*.py")):
            if path.name.startswith("_"):
                continue
            spec = importlib.util.spec_from_file_location(f"bench_wrapper_{path.stem}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            out.append(mod)
    return out


def score(planted: bool, verdict: str) -> str:
    if verdict in ("not_built", "error"):
        return verdict
    if planted:
        return "caught" if verdict == "block" else "missed"
    return "false_alarm" if verdict == "block" else "clean_pass"


def run_one(wrapper, case: dict) -> tuple[str, str, float]:
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        scenarios.write_case(case, d)
        try:
            v = wrapper.verdict(case, Path(d))
            note = ""
            if v not in ("block", "ship"):
                v, note = "error", f"verdict was {v!r}"
        except Exception as err:  # a wrapper's failure is a result, never hidden
            if type(err).__name__ == "NotBuilt":
                v, note = "not_built", str(err)
            else:
                v, note = "error", "".join(traceback.format_exception_only(type(err), err)).strip()
    return v, note, time.perf_counter() - start


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True, help="folder for the results JSON, outside the repo")
    p.add_argument("--seeds", type=int, default=10)
    p.add_argument("--wrappers", action="append", type=Path, help="a folder of wrappers (repeat it). Default bench/wrappers")
    p.add_argument("--only", action="append", help="run only the wrapper with this NAME (repeat it)")
    a = p.parse_args(argv)
    out = a.out.expanduser().resolve() if isinstance(a.out, Path) else Path(a.out).expanduser().resolve()
    if out == REPO or REPO in out.parents:
        p.error("--out must be outside the repo. Results stay private until they are reviewed")
    wrappers = load_wrappers(a.wrappers or [HERE / "wrappers"])
    if a.only:
        wrappers = [w for w in wrappers if w.NAME in a.only]
    if not wrappers:
        p.error("no wrappers found")

    all_cases = scenarios.cases(a.seeds)
    started = datetime.datetime.now(datetime.timezone.utc)
    rows, table = [], {}
    for w in wrappers:
        for case in all_cases:
            v, note, secs = run_one(w, case)
            result = score(case["planted"], v)
            rows.append({"tool": w.NAME, "case": case["id"], "scenario": case["scenario"], "seed": case["seed"],
                         "planted": case["planted"], "verdict": v, "result": result, "note": note,
                         "seconds": round(secs, 3)})
            cell = table.setdefault(w.NAME, {}).setdefault(case["scenario"], dict.fromkeys(OUTCOMES, 0))
            cell[result] += 1
    finished = datetime.datetime.now(datetime.timezone.utc)

    out.mkdir(parents=True, exist_ok=True)
    path = out / f"bench-{started:%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps({
        "spec_version": SPEC_VERSION, "seeds": a.seeds, "started": started.isoformat(), "finished": finished.isoformat(),
        "python": platform.python_version(), "platform": platform.platform(),
        "tools": {w.NAME: w.version() for w in wrappers}, "score": table, "cases": rows,
    }, indent=1), encoding="utf-8")

    print(f"{len(all_cases)} cases ({a.seeds} seeds x {len(scenarios.SCENARIOS)} scenarios x planted and twin)")
    print(f"{'tool':<26}{'scenario':<15}" + "".join(f"{o:>12}" for o in OUTCOMES))
    for tool, by in table.items():
        for scen, cell in by.items():
            print(f"{tool:<26}{scen:<15}" + "".join(f"{cell[o]:>12}" for o in OUTCOMES))
    print(f"saved {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
