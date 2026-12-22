"""adapt turns OpenTelemetry and plain JSON-lines logs into a trace the checks read.
Run from the repo root:  python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from test_check import run
from trustlayer_evals.trace import TEAM, rows_for


def attr(key, value):
    if isinstance(value, bool):
        v = {"boolValue": value}
    elif isinstance(value, int):
        v = {"intValue": str(value)}
    elif isinstance(value, list):
        v = {"arrayValue": {"values": [{"stringValue": x} for x in value]}}
    else:
        v = {"stringValue": value}
    return {"key": key, "value": v}


def span(sid, parent, start, name, **attrs):
    return {"traceId": "t1", "spanId": sid, "parentSpanId": parent, "name": name,
            "startTimeUnixNano": str(start), "attributes": [attr(k.replace("__", "."), v) for k, v in attrs.items()]}


def refund_export() -> dict:
    """One refund task: the payer agent passed its own eval, the handoff lost 'refunded', it paid twice."""
    spans = [
        span("a", "", 1, "task", trustlayer__task="R-7"),
        span("b", "a", 2, "eval payer", trustlayer__type="eval", trustlayer__agent="payer", trustlayer__passed=True),
        span("c", "a", 3, "handoff", trustlayer__type="handoff", trustlayer__from="triage", trustlayer__to="payer",
             trustlayer__fields='{"order": 41}', trustlayer__required=["order", "refunded"]),
        span("d", "c", 4, "lookup", gen_ai__operation__name="execute_tool", gen_ai__tool__name="lookup_order"),
        span("e", "c", 5, "pay", gen_ai__operation__name="execute_tool", gen_ai__tool__name="issue_refund"),
        span("f", "c", 6, "pay", gen_ai__operation__name="execute_tool", gen_ai__tool__name="issue_refund"),
        span("g", "a", 7, "chat", gen_ai__operation__name="chat"),
        span("h", "a", 8, "outcome", trustlayer__type="outcome", trustlayer__passed=False),
    ]
    return {"resourceSpans": [{"scopeSpans": [{"spans": spans[4:]}, {"spans": spans[:4]}]}]}


class Otel(unittest.TestCase):
    def adapt(self, d, doc, *extra):
        src, out = str(Path(d) / "export.json"), str(Path(d) / "run.jsonl")
        Path(src).write_text(doc if isinstance(doc, str) else json.dumps(doc), encoding="utf-8")
        return run("adapt", "otel", src, "-o", out, *extra), out

    def test_refund_paid_twice_reaches_team(self):
        with tempfile.TemporaryDirectory() as d:
            (code, _, err), out = self.adapt(d, refund_export(), "--final-tool", "issue_refund")
            self.assertEqual(code, 0, err)
            self.assertEqual(run("trace", "validate", out)[0], 0)
            [row] = rows_for(out, TEAM)
        self.assertEqual(row, {"task": "R-7", "outcome_pass": "0", "agent_evals_pass": "1",
                               "handoff_complete": "0", "actions": "2"})

    def test_events_follow_span_start_time(self):
        with tempfile.TemporaryDirectory() as d:
            _, out = self.adapt(d, refund_export())
            lines = [json.loads(x) for x in Path(out).read_text(encoding="utf-8").splitlines()]
        self.assertEqual([e["type"] for e in lines], ["meta", "eval", "handoff", "action", "action", "action", "outcome"])
        self.assertNotIn("final", lines[4])

    def test_one_export_per_line(self):
        doc = json.dumps(refund_export()) + "\n" + json.dumps({"resourceSpans": []}) + "\n"
        with tempfile.TemporaryDirectory() as d:
            (code, _, err), _ = self.adapt(d, doc)
        self.assertEqual(code, 0, err)

    def test_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            self.adapt(d, refund_export())
            before = (Path(d) / "run.jsonl").read_text(encoding="utf-8")
            (code, _, err), _ = self.adapt(d, refund_export(), "--final-tool", "issue_refund")
            self.assertEqual(code, 2)
            self.assertIn("never overwrites", err)
            self.assertEqual((Path(d) / "run.jsonl").read_text(encoding="utf-8"), before)

    def test_not_otlp(self):
        with tempfile.TemporaryDirectory() as d:
            (code, _, err), _ = self.adapt(d, {"spans": []})
        self.assertEqual(code, 2)
        self.assertIn("resourceSpans", err)


class Jsonl(unittest.TestCase):
    def test_rename_and_type(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "log.jsonl", str(Path(d) / "trace.jsonl")
            src.write_text('{"case_id": "a", "ok": true, "attempt": 1}\n{"case_id": "a", "ok": false, "attempt": 2}\n',
                           encoding="utf-8")
            code, _, err = run("adapt", "jsonl", str(src), "-o", out, "--map", "case_id=task", "--map", "ok=passed",
                               "--map", "attempt=run", "--type", "outcome")
            self.assertEqual(code, 0, err)
            code, text, _ = run("passk", out, "--k", "2")
        self.assertEqual(code, 0)
        self.assertIn("pass@1", text)

    def test_bad_map(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "log.jsonl"
            src.write_text('{"a": 1}\n', encoding="utf-8")
            code, _, err = run("adapt", "jsonl", str(src), "-o", str(Path(d) / "o.jsonl"), "--map", "a")
        self.assertEqual(code, 2)
        self.assertIn("old=new", err)

    def test_broken_output_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "log.jsonl"
            src.write_text('{"task": "a"}\n', encoding="utf-8")
            code, _, err = run("adapt", "jsonl", str(src), "-o", str(Path(d) / "o.jsonl"), "--type", "outcome")
        self.assertEqual(code, 2)
        self.assertIn("trace validate", err)


if __name__ == "__main__":
    unittest.main()
