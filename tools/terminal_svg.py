"""Run a command and save what the terminal showed as an SVG, so no output image is typed by hand.
The image carries the command, the exact output, the exit code, the commit, the Python version
and the time of the run.

  python3 tools/terminal_svg.py assets/check_passk.svg python3 check.py passk samples/runs.csv
"""
from __future__ import annotations

import platform
import subprocess
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path

NAVY, ORANGE, TEXT, DIM = "#14213d", "#fca311", "#e5e5e5", "#9aa5b8"
CHAR_W, LINE_H, PAD, SIZE = 8.45, 21, 22, 14


def main() -> int:
    out_path, cmd = Path(sys.argv[1]), sys.argv[2:]
    run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip() or "no commit"
    shown = " ".join(cmd)
    body = (run.stdout + run.stderr).rstrip("\n").split("\n")
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    foot = f"exit code {run.returncode}  |  commit {commit}  |  Python {platform.python_version()}  |  {when}"
    lines = [("$ " + shown, ORANGE)] + [(line, TEXT) for line in body] + [("", TEXT), (foot, DIM)]
    width = int(max(len(text) for text, _ in lines) * CHAR_W + 2 * PAD)
    height = len(lines) * LINE_H + 2 * PAD
    rows = "\n".join(
        f'<text x="{PAD}" y="{PAD + (i + 1) * LINE_H - 6}" fill="{color}" xml:space="preserve">{escape(text)}</text>'
        for i, (text, color) in enumerate(lines))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'role="img" aria-label="{escape(shown)}">\n'
           f'<rect width="100%" height="100%" rx="10" fill="{NAVY}"/>\n'
           f'<g font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="{SIZE}">\n{rows}\n</g>\n</svg>\n')
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    print(f"{out_path}: {len(body)} lines of output, exit code {run.returncode}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
