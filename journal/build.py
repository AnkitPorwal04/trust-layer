"""Build one volume of the journal into a single Markdown file.

  python3 journal/build.py vol-1 --out ~/journal-vol-1.md

Chapters come from journal/<volume>/toc.json in order. A chapter file not written yet is built as its
edition's title, with a pointer to the edition, so the volume always builds. Never overwrites a file.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def edition_title(folder: str) -> str:
    lines = (REPO / "editions" / folder / "README.md").read_text(encoding="utf-8").splitlines()
    if len(lines) > 1 and lines[1].startswith("## "):
        return lines[1][3:].strip()
    first = lines[0].lstrip("# ").strip()
    return first.split(": ", 1)[1] if first.lower().startswith("edition") and ": " in first else first


def build(volume: str) -> str:
    toc = json.loads((HERE / volume / "toc.json").read_text(encoding="utf-8"))
    parts = [f"# {toc['title']}\n"]
    parts += [f"{i}. {edition_title(c['folder'])} (edition {c['edition']})"
              for i, c in enumerate(toc["chapters"], start=1)]
    for c in toc["chapters"]:
        chapter = HERE / volume / c["file"]
        if chapter.is_file():
            parts.append("\n" + chapter.read_text(encoding="utf-8").strip())
        else:
            parts.append(f"\n## {edition_title(c['folder'])}\n\nEdition {c['edition']}. Still to come. "
                         f"The experiment is in `editions/{c['folder']}`.")
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Build one journal volume into one Markdown file.")
    p.add_argument("volume", help="a folder in journal/, such as vol-1")
    p.add_argument("--out", required=True, help="the file to write. An existing file is never overwritten")
    a = p.parse_args(argv)
    text = build(a.volume)
    try:
        with open(Path(a.out).expanduser(), "x", encoding="utf-8") as f:
            f.write(text)
    except FileExistsError:
        p.error(f"{a.out} already exists")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
