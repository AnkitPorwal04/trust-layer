"""Reading the CSV every check starts from, and the errors it raises."""
from __future__ import annotations

import csv
import json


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
    A .jsonl or .ndjson file is read as a trace (spec/trace-v1.md) and turned into the same rows,
    or, when its first line has no type field, as flat rows with the CSV columns as keys."""
    from .trace import TRACE_SUFFIXES, is_trace, rows_for
    if is_trace(path):
        return rows_for(path, needed)
    if str(path).lower().endswith(TRACE_SUFFIXES):
        return read_json_lines(path, needed, optional)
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


class Rows(list):
    """Rows read from JSON Lines, with the file line each row came from."""
    lines: list[int]


def numbered(rows: list[dict]):
    """(row number for error messages, row). A CSV row counts the header as row 1."""
    return zip(getattr(rows, "lines", range(2, len(rows) + 2)), rows)


def _cell(value, path: str, n: int, column: str) -> str:
    """A JSON value as the text a CSV cell would hold."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return str(value).strip()
    raise BadInput(f"{path}, line {n}: {column} must be text, a number, true, false or null")


def read_json_lines(path: str, needed: tuple[str, ...], optional: tuple[str, ...] = ()) -> list[dict]:
    """Flat JSON Lines: one object per line, keys matched to the CSV columns without case.
    A key missing from a line reads as an empty cell, as in a short CSV row."""
    try:
        f = open(path, encoding="utf-8-sig")
    except OSError as err:
        raise MissingColumns(f"cannot open {path}: {err.strerror}") from None
    records, lines, seen = [], [], set()
    with f:
        for n, text in enumerate(f, start=1):
            if not text.strip():
                continue
            try:
                record = json.loads(text)
            except ValueError as err:
                raise BadInput(f"{path}, line {n}: not valid JSON ({getattr(err, 'msg', err)})") from None
            if not isinstance(record, dict):
                raise BadInput(f"{path}, line {n}: each line must be one JSON object")
            record = {str(k).strip().lower(): v for k, v in record.items()}
            seen.update(record)
            records.append(record)
            lines.append(n)
    if not records:
        raise BadInput(f"{path} has no rows")
    missing = [c for c in needed if c not in seen]
    if missing:
        raise MissingColumns(f"{path} needs the keys {', '.join(needed)}. Missing: {', '.join(missing)}")
    wanted = needed + tuple(c for c in optional if c in seen)
    rows = Rows({c: _cell(r.get(c), path, n, c) for c in wanted} for r, n in zip(records, lines))
    rows.lines = lines
    return rows


def as_bool(value: str, path: str, line: int) -> bool:
    v = value.lower()
    if v in YES:
        return True
    if v in NO:
        return False
    raise BadInput(f"{path}, row {line}: cannot read {value!r} as pass or fail. Use 1 or 0.")
