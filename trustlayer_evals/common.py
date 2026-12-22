"""Reading the CSV every check starts from, and the errors it raises."""
from __future__ import annotations

import csv


YES = {"1", "true", "t", "yes", "y", "pass", "passed", "ok", "success"}
NO = {"0", "false", "f", "no", "n", "fail", "failed", "error", "failure"}


class BadInput(Exception):
    pass


class MissingColumns(BadInput):
    """The file is missing, or lacks a column the check needs. The error also points to init."""


# Reading the CSV ----------------------------------------------------------------
def read_rows(path: str, needed: tuple[str, ...], optional: tuple[str, ...] = ()) -> list[dict]:
    """Rows of the CSV with the needed columns, header matched without case.
    Optional columns are included when the file has them.
    A .jsonl or .ndjson file is read as a trace (spec/trace-v1.md) and turned into the same rows."""
    from .trace import is_trace, rows_for
    if is_trace(path):
        return rows_for(path, needed)
    try:
        f = open(path, newline="", encoding="utf-8-sig")
    except OSError as err:
        raise MissingColumns(f"cannot open {path}: {err.strerror}") from None
    with f:
        reader = csv.DictReader(f)
        names = {(n or "").strip().lower(): n for n in (reader.fieldnames or [])}
        missing = [c for c in needed if c not in names]
        if missing:
            raise MissingColumns(f"{path} needs the columns {', '.join(needed)}. Missing: {', '.join(missing)}")
        wanted = needed + tuple(c for c in optional if c in names)
        rows = [{c: (row[names[c]] or "").strip() for c in wanted} for row in reader]
    if not rows:
        raise BadInput(f"{path} has a header and no rows")
    return rows


def as_bool(value: str, path: str, line: int) -> bool:
    v = value.lower()
    if v in YES:
        return True
    if v in NO:
        return False
    raise BadInput(f"{path}, row {line}: cannot read {value!r} as pass or fail. Use 1 or 0.")
