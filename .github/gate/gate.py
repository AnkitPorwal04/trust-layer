"""The pull request gate. Each check reads the pull request as data and never runs its code.

  python3 .github/gate/gate.py <check>

Reads REPO, PR, ASSOC (the author's association with the repo) and PR_DIR (a checkout of
the pull request) from the environment, and the pull request itself through `gh api`.
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO, PR = os.environ["REPO"], os.environ["PR"]
OWNER = os.environ.get("ASSOC", "") == "OWNER"
BOT = os.environ.get("PR_AUTHOR", "") == "dependabot[bot]"
PR_DIR = Path(os.environ.get("PR_DIR", "pr")).resolve()

MAX_ADDED, MAX_FILES, MAX_BYTES, MAX_LINE = 400, 12, 200_000, 130
ALLOWED_TYPES = {".py", ".md", ".csv", ".jsonl", ".json", ".yml", ".yaml", ".svg", ".toml"}
ALLOWED_NAMES = {"LICENSE", "CODEOWNERS", ".gitignore", ".gitattributes", "CITATION.cff"}
OWNER_ONLY = (".github/", "tools/", "bench/", "action.yml", "pyproject.toml", "LICENSE", "CODEOWNERS", ".gitattributes",
              ".gitignore", "telemetry.py")
PACKAGING = re.compile(r"(^|/)(requirements[^/]*\.txt|setup\.py|setup\.cfg|Pipfile|poetry\.lock|uv\.lock|environment\.ya?ml)$")
BANNED_IMPORTS = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "xmlrpc",
                  "webbrowser", "ctypes", "pickle", "marshal", "shelve", "subprocess", "multiprocessing", "pty",
                  "importlib", "runpy", "code", "codeop", "asyncio", "socketserver", "requests", "httpx", "aiohttp"}
BANNED_CALLS = {"eval", "exec", "compile", "__import__", "breakpoint"}
BANNED_OS = {"system", "popen", "remove", "unlink", "rmdir", "removedirs", "rename", "replace", "chmod", "chown",
             "kill", "fork", "putenv", "startfile"}
SECRETS = [r"AKIA[0-9A-Z]{16}", r"gh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{30,}", r"sk-[A-Za-z0-9_-]{24,}",
           r"xox[baprs]-[A-Za-z0-9-]{10,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"AIza[0-9A-Za-z_-]{35}"]


def api(path: str):
    out = subprocess.run(["gh", "api", "--paginate", "--slurp", path], capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        sys.exit(f"could not read {path}: {out.stderr.strip()[:200]}")
    pages = json.loads(out.stdout)
    return [x for page in pages for x in page] if pages and isinstance(pages[0], list) else pages[0]


def changed() -> list[dict]:
    return api(f"repos/{REPO}/pulls/{PR}/files")


def present(files: list[dict], suffix: str = "") -> list[tuple[str, Path]]:
    """Changed files that still exist in the pull request, as (name, path). Links are refused."""
    out = []
    for f in files:
        path = PR_DIR / f["filename"]
        if f["status"] == "removed" or not f["filename"].endswith(suffix):
            continue
        if path.is_symlink() or PR_DIR not in path.resolve().parents:
            sys.exit(f"{f['filename']} is a link or points outside the repository")
        if path.is_file():
            out.append((f["filename"], path))
    return out


def trees(files) -> list[tuple[str, ast.AST]]:
    out = []
    for name, path in present(files, ".py"):
        try:
            out.append((name, ast.parse(path.read_text(encoding="utf-8"), filename=name, feature_version=(3, 10))))
        except (SyntaxError, UnicodeDecodeError) as err:
            sys.exit(f"{name} does not parse as Python 3.10: {err}")
    return out


def added_lines(files) -> list[tuple[str, str]]:
    return [(f["filename"], line[1:]) for f in files for line in (f.get("patch") or "").split("\n")
            if line.startswith("+") and not line.startswith("+++")]


USES = re.compile(r"^\s*(-\s+)?uses:\s*[\w.-]+/[\w./-]+@[\w.-]+\s*(#.*)?$")


def action_bump(files) -> bool:
    """Dependabot moving a GitHub Action to a new version, and nothing else: every changed file is a workflow or
    action.yml, and every changed line is a `uses: owner/action@version` line. Only then does the bot skip the
    three checks it cannot meet (a linked issue, owner-only paths, a sign-off). Every other check still runs."""
    if not BOT or not files:
        return False
    for f in files:
        name = f["filename"]
        if f["status"] != "modified" or not (name.startswith(".github/workflows/") or name == "action.yml"):
            return False
        lines = [line[1:] for line in (f.get("patch") or "").split("\n")
                 if line[:1] in "+-" and not line.startswith(("+++", "---"))]
        if not lines or not all(USES.match(line) for line in lines):
            return False
    return True


# The checks. Each returns a list of problems; an empty list passes. --------------------------
def linked_issue(files):
    if OWNER or action_bump(files):
        return []
    body = api(f"repos/{REPO}/pulls/{PR}").get("body") or ""
    numbers = re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+#(\d+)", body)
    if not numbers:
        return ["The description must say which open issue this closes, for example: Closes #12"]
    out = []
    for n in numbers:
        issue = api(f"repos/{REPO}/issues/{n}")
        if "pull_request" in issue or issue.get("state") != "open":
            out.append(f"#{n} is not an open issue")
    return out


def size(files):
    if OWNER:  # the limits keep outside pull requests reviewable; the maintainer's batches are reviewed by CI
        return []
    added = sum(f["additions"] for f in files)
    too_many = f"{added} added lines, the limit is {MAX_ADDED}. Split it into smaller pull requests."
    return ([too_many] if added > MAX_ADDED else []) + \
           ([f"{len(files)} files changed, the limit is {MAX_FILES}"] if len(files) > MAX_FILES else [])


def file_types(files):
    out = []
    for name, path in present(files):
        if Path(name).suffix not in ALLOWED_TYPES and Path(name).name not in ALLOWED_NAMES:
            out.append(f"{name}: this file type is not accepted")
        if path.stat().st_size > MAX_BYTES:
            out.append(f"{name}: {path.stat().st_size:,} bytes, the limit is {MAX_BYTES:,}")
        if b"\0" in path.read_bytes()[:8000]:
            out.append(f"{name}: binary files are not accepted")
    return out


def protected_paths(files):
    if OWNER or action_bump(files):
        return []
    return [f"{f['filename']}: only the maintainer changes workflows, tooling, packaging and the license"
            for f in files if f["filename"].startswith(OWNER_ONLY) or f.get("previous_filename", "").startswith(OWNER_ONLY)]


def frozen_editions(files):
    if OWNER:
        return []
    return [f"{f['filename']}: edition folders are frozen once the article is published. Open an issue instead."
            for f in files if f["filename"].startswith("editions/") or f.get("previous_filename", "").startswith("editions/")]


def tests_with_code(files):
    names = {f["filename"] for f in files}
    code = any(n.startswith("trustlayer_evals/") for n in names)
    tested = any(n.startswith("tests/") for n in names)
    return ["trustlayer_evals/ changed and tests/ did not. Every change to a check needs a test."] if code and not tested else []


def no_new_dependencies(files):
    return [f"{f['filename']}: this repo has no dependencies and no install step"
            for f in files if PACKAGING.search(f["filename"])]


def stdlib_only(files):
    local = {"check", "trustlayer_evals"}
    out = []
    for name, tree in trees(files):
        for node in ast.walk(tree):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                   [node.module or ""] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
            for mod in mods:
                top = mod.split(".")[0]
                # a file in the same folder, or a folder or file at the top of the repo: part of the pull request,
                # so the gate checks it too
                ours = any(p.exists() for p in ((PR_DIR / name).parent / f"{top}.py", PR_DIR / top, PR_DIR / f"{top}.py"))
                if top and top not in sys.stdlib_module_names and top not in local and not ours:
                    out.append(f"{name}, line {node.lineno}: {top} is not in the standard library")
    return out


def no_network_no_exec(files):
    out = []
    for name, tree in trees(files):
        if name.startswith(OWNER_ONLY):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                for mod in mods:
                    if mod.split(".")[0] in BANNED_IMPORTS:
                        out.append(f"{name}, line {node.lineno}: importing {mod} is not allowed. "
                                   "The checks work offline and run nothing.")
            elif isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Name) and f.id in BANNED_CALLS:
                    out.append(f"{name}, line {node.lineno}: {f.id}() is not allowed")
                if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "os" and \
                        (f.attr in BANNED_OS or f.attr.startswith(("exec", "spawn"))):
                    out.append(f"{name}, line {node.lineno}: os.{f.attr}() is not allowed")
            elif isinstance(node, ast.Attribute) and node.attr in ("__globals__", "__builtins__", "__subclasses__", "__code__"):
                out.append(f"{name}, line {node.lineno}: {node.attr} is not allowed")
    return out


def python_310(files):
    trees(files)        # exits with the reason when a file does not parse
    return []


def style(files):
    out = []
    for name, path in present(files, ".py"):
        text = path.read_text(encoding="utf-8")
        if text and not text.endswith("\n"):
            out.append(f"{name}: must end with a newline")
        for n, line in enumerate(text.split("\n"), start=1):
            if "\t" in line:
                out.append(f"{name}, line {n}: tab character, use spaces")
            if line != line.rstrip():
                out.append(f"{name}, line {n}: trailing spaces")
            if len(line) > MAX_LINE:
                out.append(f"{name}, line {n}: {len(line)} characters, the limit is {MAX_LINE}")
    return out[:25]


def no_secrets(files):
    return [f"{name}: an added line looks like a credential ({pattern[:12]}...)"
            for name, line in added_lines(files) for pattern in SECRETS if re.search(pattern, line)]


def commit_messages(files):
    out = []
    for c in api(f"repos/{REPO}/pulls/{PR}/commits"):
        message = c["commit"]["message"]
        if re.search(r"(?im)^\s*co-authored-by:", message):
            out.append(f"{c['sha'][:7]}: remove the Co-authored-by line. One author per commit.")
        if not message.strip() or len(message.split("\n")[0]) > 100:
            out.append(f"{c['sha'][:7]}: the first line of the message must be 1 to 100 characters")
    return out


def dco_signoff(files):
    """Every commit must carry a Signed-off-by line matching its author (the DCO).
    This keeps the right to license the project clear as it grows. The maintainer is exempt, and so is
    Dependabot when it only moves an action to a new version (a bot cannot certify the DCO)."""
    if OWNER or action_bump(files):
        return []
    out = []
    for c in api(f"repos/{REPO}/pulls/{PR}/commits"):
        message = c["commit"]["message"]
        author = c["commit"]["author"]
        signoffs = re.findall(r"(?im)^\s*signed-off-by:\s*(.+?)\s*<([^>]+)>\s*$", message)
        if not signoffs:
            out.append(f"{c['sha'][:7]}: no Signed-off-by line. Commit with git commit -s so the "
                       f"sign-off reads: Signed-off-by: {author['name']} <{author['email']}>")
        elif not any(email.lower() == author["email"].lower() for _, email in signoffs):
            out.append(f"{c['sha'][:7]}: the Signed-off-by email does not match the commit author {author['email']}")
    return out


def docs_for_flags(files):
    readme = PR_DIR / "README.md"
    text = readme.read_text(encoding="utf-8") if readme.is_file() and not readme.is_symlink() else ""
    flags = {m for name, line in added_lines(files) if name.startswith("trustlayer_evals/")
             for m in re.findall(r"add_argument\(\s*[\"'](--[a-z][a-z0-9-]*)[\"']", line)}
    return [f"{flag} is new in check.py and README.md does not mention it" for flag in sorted(flags) if flag not in text]


CHECKS = {
    "linked-issue": linked_issue, "size": size, "file-types": file_types, "protected-paths": protected_paths,
    "frozen-editions": frozen_editions, "tests-with-code": tests_with_code, "no-new-dependencies": no_new_dependencies,
    "stdlib-only": stdlib_only, "no-network-no-exec": no_network_no_exec, "python-3.10": python_310, "style": style,
    "no-secrets": no_secrets, "commit-messages": commit_messages, "docs-for-flags": docs_for_flags,
    "dco-signoff": dco_signoff,
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        sys.exit("usage: gate.py <" + " | ".join(CHECKS) + ">")
    problems = CHECKS[sys.argv[1]](changed())
    for p in problems:
        print(f"::error::{p}")
    print(f"{sys.argv[1]}: {'passed' if not problems else str(len(problems)) + ' problem(s)'}")
    sys.exit(1 if problems else 0)
