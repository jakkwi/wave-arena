"""PreToolUse hook for Bash and PowerShell: blocks unsafe commands, secret reads,
destructive AWS calls and AI attribution, and applies the git push policy.

Based on the global guard_bash.py (claude-config) plus the Wave Arena AWS checks.
While this project copy exists the global hook steps aside, so this file must keep
every global block. Cross-platform: standard library only, runs with Python 3.10+.

Exit code 2 blocks the call and sends stderr back to the agent. For git push the
hook prints a permission decision instead: allow for the session's own issue
branch, ask for anything else.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ASK = "Ask the user first."

BLOCKED: list[tuple[str, str]] = [
    # destructive file and git operations
    (
        r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r",
        "Recursive force delete is blocked. Delete specific files instead.",
    ),
    (
        r"Remove-Item\b.*-Recurse\b.*-Force|Remove-Item\b.*-Force\b.*-Recurse",
        "Recursive force delete is blocked.",
    ),
    (r"\brd\s+/s\b|\brmdir\s+/s\b", "Recursive directory delete is blocked."),
    (r"\bgit\s+push\b.*(--force\b|--force-with-lease\b|\s-f\b)", "Force push is blocked."),
    (r"\bgit\s+reset\s+--hard\b", f"git reset --hard is blocked. {ASK}"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f", f"git clean -f is blocked. {ASK}"),
    # discarding uncommitted work
    (
        r"\bgit\s+checkout\b[^;&|\n]*?\s(--|\.)(?=\s|$|[;&|])",
        f"git checkout -- / checkout . discards uncommitted changes. {ASK}",
    ),
    (
        r"\bgit\s+restore\b(?![^;&|\n]*--staged)",
        f"git restore discards uncommitted changes. {ASK}",
    ),
    (r"\bgit\s+stash\s+(drop|clear)\b", f"Dropping stashes loses work. {ASK}"),
    (
        r"\bgit\s+branch\s+((?-i:-D)|--delete\s+--force|-d\s+-f)(?=\s|$)",
        f"Force-deleting a branch. {ASK}",
    ),
    (
        r"--no-verify\b|--no-gpg-sign\b",
        "Skipping hooks or signing is blocked. Fix what failed instead.",
    ),
    # remote code execution and supply chain
    (
        r"\b(curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^|]*\|\s*"
        r"(sh|bash|zsh|python\d*|pwsh|powershell|iex)\b",
        "Piping downloaded content into a shell is blocked.",
    ),
    (r"\b(iex|Invoke-Expression)\b", "Invoke-Expression is blocked."),
    (
        r"--index-url|--extra-index-url|--registry[= ]|UV_INDEX_URL|PIP_INDEX_URL",
        "Custom package indexes or registries are blocked.",
    ),
    # secrets
    (
        r"(cat|type|Get-Content|gc|less|more|head|tail|bat)\s+[^|;&>\n]*\.env(?![\w.]*example)\b",
        "Reading .env files is blocked.",
    ),
    (
        r"(cat|type|Get-Content|gc|less|more|head|tail|bat)\s+[^|;&>\n]*"
        r"(id_rsa|id_ed25519|\.pem\b|\.key\b|credentials|\.aws[/\\])",
        "Reading key or credential files is blocked.",
    ),
    (
        r"\$env:[A-Z_]*(KEY|TOKEN|SECRET)|echo\s+\$\{?[A-Z_]*(KEY|TOKEN|SECRET)",
        "Printing secrets from the environment is blocked.",
    ),
    (
        r"\baws\s+configure\s+(get|export-credentials)|\baws\s+sts\s+get-session-token",
        "Reading AWS credentials is blocked.",
    ),
    (r"\baws\s+iam\s+create-access-key\b", "Creating IAM access keys is blocked."),
    # destructive AWS operations (ask the user to run these themselves)
    (r"\bcdk\s+destroy\b", "cdk destroy is blocked. The user runs it themselves."),
    (
        r"\baws\s+s3\s+(rb|rm)\b|\baws\s+s3api\s+delete-|\baws\s+dynamodb\s+delete-"
        r"|\baws\s+cloudformation\s+delete-stack\b",
        "Deleting AWS resources is blocked. The user runs it themselves.",
    ),
    # attribution
    (r"Co-Authored-By", "Do not add Co-Authored-By trailers or any AI attribution."),
    (r"Generated with \[?Claude", "Do not add AI attribution to commits or PRs."),
]

# git push: task sessions push their own issue branch without a prompt, nothing
# ever pushes to main or master, and every other push asks.
PUSH = re.compile(r"\bgit\s+push\b")
PUSH_TO_MAIN = re.compile(r"\bgit\s+push\b[^;&|\n]*[\s:](main|master)(?=\s|$|[;&|])")
# An issue branch: issue-<n>-name, or a typed prefix with the issue number.
ISSUE_BRANCH = r"(issue-|(feature|fix|refactor|docs|chore)/)\d+[\w.-]*"
OWN_BRANCH = re.compile(
    rf"git\s+push(\s+(-u|--set-upstream))?\s+origin\s+{ISSUE_BRANCH}", re.IGNORECASE
)
BARE_PUSH = re.compile(r"git\s+push(\s+origin)?")


def check(cmd: str) -> str | None:
    """Return the block message for a command, or None if it is allowed."""
    for pattern, msg in BLOCKED:
        if re.search(pattern, cmd, re.IGNORECASE):
            return msg
    return None


def project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())


def current_issue_branch() -> bool:
    """True if HEAD is an issue branch tracking the same-named branch on origin."""

    def git(*args: str) -> str:
        r = subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            cwd=project_dir(),
            timeout=10,
            check=False,
        )
        return r.stdout.strip() if r.returncode == 0 else ""

    try:
        branch = git("branch", "--show-current")
        upstream = git("rev-parse", "--abbrev-ref", "@{upstream}")
    except (OSError, subprocess.TimeoutExpired):
        return False
    return bool(re.fullmatch(ISSUE_BRANCH, branch)) and upstream == f"origin/{branch}"


def push_decision(cmd: str) -> tuple[str, str] | None:
    """For a git push: ("block", reason), ("allow", reason) or ("ask", reason)."""
    if not PUSH.search(cmd):
        return None
    if PUSH_TO_MAIN.search(cmd):
        return "block", "Pushing to main or master is blocked. Push the issue branch and open a PR."
    # Only a lone push command is auto-approved, so nothing chained to it slips through.
    lone = cmd.strip()
    if OWN_BRANCH.fullmatch(lone):
        return "allow", "Task sessions push their own issue branch."
    if BARE_PUSH.fullmatch(lone) and current_issue_branch():
        return "allow", "Push of the current issue branch to its own upstream."
    return "ask", "Push that is not the session's own issue branch."


def main() -> int:
    data = json.load(sys.stdin)
    cmd = data.get("tool_input", {}).get("command", "")
    if not isinstance(cmd, str):
        cmd = " ".join(map(str, cmd))
    msg = check(cmd)
    if msg:
        print(msg, file=sys.stderr)
        return 2
    push = push_decision(cmd)
    if push is None:
        return 0
    decision, reason = push
    if decision == "block":
        print(reason, file=sys.stderr)
        return 2
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
