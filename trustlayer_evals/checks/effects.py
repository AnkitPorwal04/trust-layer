"""Check 3: said it against did it (edition 18)."""
from __future__ import annotations

from ..common import as_bool, numbered, read_rows


def effects_numbers(path: str) -> dict:
    rows = read_rows(path, ("task", "text_pass", "effect_pass"))
    said_not_done = []
    text = effect = 0
    for line, row in numbered(rows):
        t, e = as_bool(row["text_pass"], path, line), as_bool(row["effect_pass"], path, line)
        text, effect = text + t, effect + e
        if t and not e:
            said_not_done.append(row["task"])
    return {"n": len(rows), "text": text, "effect": effect, "said_not_done": said_not_done}


def cmd_effects(args) -> int:
    r = effects_numbers(args.csv)
    gap = r["said_not_done"]
    shown = f"   ({', '.join(gap[:10])}{' ...' if len(gap) > 10 else ''})" if gap else ""
    print(f"{r['n']} tasks")
    print(f"reply looked right:     {r['text']} of {r['n']}   {r['text'] / r['n']:.0%}")
    print(f"effect was right:       {r['effect']} of {r['n']}   {r['effect'] / r['n']:.0%}")
    print(f"said it, did not do it: {len(gap)}{shown}")
    return 1 if args.gate and gap else 0
