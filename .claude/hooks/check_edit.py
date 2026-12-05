"""PostToolUse hook for Edit/Write: no new long dashes, no AI attribution.

Based on the global check_edit.py (claude-config) plus the attribution check.
Only lines that are new compared to the last commit are checked, so older text
does not block an edit. Exit 2 shows the problem to the agent so it fixes it.
Formatting is not applied here: rewriting the file after an edit makes the agent's
view of it stale and breaks the next Edit. Cross-platform: standard library only.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

DASHES = (chr(0x2014), chr(0x2013))  # em dash, en dash
ATTRIBUTION = re.compile(r"^\s*Co-Authored-By:\s*Claude|Generated with \[Claude", re.IGNORECASE)


def project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())


def committed_lines(p: Path) -> set[str]:
    try:
        root = project_dir().resolve()
        rel = p.resolve().relative_to(root).as_posix()
        old = subprocess.run(
            ["git", "show", f"HEAD:{rel}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=root,
            check=False,
        )
        return set(old.stdout.splitlines()) if old.returncode == 0 else set()
    except (ValueError, OSError):
        return set()


def find_problems(text: str, old: set[str]) -> list[str]:
    dash_lines: list[int] = []
    attr_lines: list[int] = []
    for i, line in enumerate(text.splitlines(), start=1):
        if line in old:
            continue
        if any(d in line for d in DASHES):
            dash_lines.append(i)
        if ATTRIBUTION.search(line):
            attr_lines.append(i)
    problems = []
    if dash_lines:
        problems.append(
            f"long dash on new line(s) {dash_lines}. "
            "Use a comma, colon, parentheses or a plain hyphen."
        )
    if attr_lines:
        problems.append(f"AI attribution on line(s) {attr_lines}. Remove it.")
    return problems


def main() -> int:
    data = json.load(sys.stdin)
    path = Path(data.get("tool_input", {}).get("file_path", ""))
    if not path.is_file():
        return 0
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return 0

    problems = find_problems(text, committed_lines(path))
    if problems:
        print(f"{path}: " + " ".join(problems), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
