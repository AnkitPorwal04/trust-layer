"""Rebuild the sample CSVs from the editions' own results, so the samples and the
articles can never disagree. Run from the repo root:  python3 samples/build_samples.py
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ED = ROOT / "editions"
OUT = ROOT / "samples"


def read(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(name: str, header: list[str], rows: list[list]) -> None:
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"samples/{name}: {len(rows)} rows")


# Edition 19: 200 tasks, 20 runs each. One row per run. The group is the length of the tool chain.
runs = []
for r in read(ED / "tl-19-pass-k" / "results.csv"):
    passes = int(r["passes"])
    tools = "1 tool" if r["length"] == "1" else f"{r['length']} tools"
    runs += [[r["task"], tools, i + 1, 1 if i < passes else 0] for i in range(20)]
write("runs.csv", ["task", "group", "run", "passed"], runs)

# Edition 17: the 40 tuning replies, graded by a human and by each judge.
tune = [r for r in read(ED / "tl-17-judge" / "results.csv") if r["split"] == "tune"]
write("labels_tone_judge.csv", ["id", "human", "judge"], [[r["id"], r["human"], r["v1"]] for r in tune])
write("labels_rubric_judge.csv", ["id", "human", "judge"], [[r["id"], r["human"], r["v2"]] for r in tune])

# Edition 18: the replay agent, which says the right words and changes nothing.
replay = [r for r in read(ED / "tl-18-effects" / "results.csv") if r["agent"] == "replay"]
write("effects.csv", ["task", "text_pass", "effect_pass"],
      [[r["ticket"], r["text_pass"], r["effect_pass"]] for r in replay])

# Edition 20: one row per refund ticket for the plain team, with the one agent baseline beside it.
team = read(ED / "tl-20-team" / "tickets.csv")
write("team.csv", list(team[0]), [list(r.values()) for r in team])

# Edition 21: 250 questions a week for 10 weeks.
scores = read(ED / "tl-21-drift" / "scores.csv")
write("scores.csv", list(scores[0]), [list(r.values()) for r in scores])

# Edition 22: how sure the agent said it was, and whether it was right.
answers = read(ED / "tl-22-sure" / "answers.csv")
write("answers.csv", list(answers[0]), [list(r.values()) for r in answers])
