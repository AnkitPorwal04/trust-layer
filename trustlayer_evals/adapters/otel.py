"""OpenTelemetry spans (OTLP JSON, as a collector's file exporter writes them) to a Trust Layer trace.

A span becomes an event in two ways:
  - it has trustlayer.* attributes: trustlayer.type, trustlayer.task, trustlayer.passed and so on.
    trustlayer.fields is a JSON object written as a string, trustlayer.required a list of names.
  - it is a tool call (gen_ai.operation.name = execute_tool): an action named after gen_ai.tool.name.
    Tools named with --final-tool are marked final, the ones a customer would feel twice.
A span without trustlayer.task takes it from the nearest parent span that has one, then from its trace id.
"""
from __future__ import annotations

import json

from ..common import BadInput

PREFIX = "trustlayer."


def _value(v: dict):
    if "stringValue" in v:
        return v["stringValue"]
    if "boolValue" in v:
        return v["boolValue"]
    if "intValue" in v:
        return int(v["intValue"])
    if "doubleValue" in v:
        return v["doubleValue"]
    if "arrayValue" in v:
        return [_value(x) for x in v["arrayValue"].get("values", [])]
    return None


def _spans(path: str) -> list[dict]:
    try:
        text = open(path, encoding="utf-8-sig").read()
    except OSError as err:
        raise BadInput(f"cannot open {path}: {err.strerror}") from None
    try:
        docs = [json.loads(text)]
    except ValueError:
        try:
            docs = [json.loads(line) for line in text.splitlines() if line.strip()]
        except ValueError:
            raise BadInput(f"{path} is not OTLP JSON: neither one JSON document nor one per line") from None
    spans = []
    for doc in docs:
        if not isinstance(doc, dict) or "resourceSpans" not in doc:
            raise BadInput(f"{path} is not OTLP JSON: resourceSpans is missing")
        for rs in doc["resourceSpans"]:
            for ss in rs.get("scopeSpans", []):
                spans += ss.get("spans", [])
    return spans


def otel_events(path: str, final_tools: tuple[str, ...] = ()) -> list[dict]:
    spans = _spans(path)
    attrs = {}
    by_id = {}
    for s in spans:
        a = {x["key"]: _value(x.get("value", {})) for x in s.get("attributes", [])}
        attrs[id(s)] = a
        if s.get("spanId"):
            by_id[(s.get("traceId"), s["spanId"])] = s

    def task_of(s: dict):
        seen = set()
        while s is not None and id(s) not in seen:
            seen.add(id(s))
            a = attrs[id(s)]
            if PREFIX + "task" in a:
                return a[PREFIX + "task"], a.get(PREFIX + "run")
            s = by_id.get((s.get("traceId"), s.get("parentSpanId")))
        return None, None

    events = []
    for s in sorted(spans, key=lambda s: int(s.get("startTimeUnixNano", 0) or 0)):
        a = attrs[id(s)]
        task, run = task_of(s)
        if task is None:
            task = s.get("traceId")
        if PREFIX + "type" in a:
            e = {k[len(PREFIX):]: v for k, v in a.items() if k.startswith(PREFIX)}
            if isinstance(e.get("fields"), str):
                try:
                    e["fields"] = json.loads(e["fields"])
                except ValueError:
                    raise BadInput(f"{path}: span {s.get('spanId')} has trustlayer.fields that is not JSON") from None
        elif a.get("gen_ai.operation.name") == "execute_tool":
            name = a.get("gen_ai.tool.name") or s.get("name", "")
            e = {"type": "action", "name": name}
            if name in final_tools:
                e["final"] = True
        else:
            continue
        e.setdefault("task", task)
        if run is not None:
            e.setdefault("run", run)
        e = {"type": e.pop("type"), "task": e.pop("task"), **e}
        events.append(e)
    if not events:
        raise BadInput(f"{path}: no span has trustlayer.* attributes or is a tool call, so there is nothing to write")
    return events
