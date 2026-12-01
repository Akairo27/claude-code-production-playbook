#!/usr/bin/env python3
"""PreToolUse hook for Edit and Write: keep the agent out of files it must not touch.

Blocks, with the reason fed back to Claude:
  * secrets files (``.env``, ``.env.local`` ...; ``.env.example`` is allowed);
  * the agent's own rules: ``CLAUDE.md`` and anything under ``.claude/``;
  * an existing, git-tracked migration. Migrations are forward-only: a new
    migration file is fine, editing one that may already have run is not.

Exit code 2 blocks the call and shows stderr to Claude; 0 allows it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any

MIGRATIONS_DIRECTORY = PurePosixPath("db/migrations")
RULE_FILES = frozenset({"CLAUDE.md"})
RULE_DIRECTORY = ".claude"
ALLOWED_ENV_FILES = frozenset({".env.example"})
BLOCK_EXIT_CODE = 2

TrackedLookup = Callable[[Path, PurePosixPath], bool]


def is_tracked(project_dir: Path, relative_path: PurePosixPath) -> bool:
    """True if git tracks ``relative_path`` inside ``project_dir``."""
    git = shutil.which("git")
    if git is None:
        return False
    try:
        subprocess.run(
            [git, "ls-files", "--error-unmatch", "--", str(relative_path)],
            cwd=project_dir,
            capture_output=True,
            check=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def relative_to_project(file_path: str, project_dir: Path) -> PurePosixPath | None:
    """Return ``file_path`` relative to the project, or None if it is outside."""
    absolute = (project_dir / file_path).resolve()
    try:
        return PurePosixPath(absolute.relative_to(project_dir.resolve()).as_posix())
    except ValueError:
        return None


def is_secrets_file(path: PurePosixPath) -> bool:
    """True for ``.env`` and ``.env.*`` files other than the example."""
    name = path.name
    is_env = name == ".env" or name.startswith(".env.")
    return is_env and name not in ALLOWED_ENV_FILES


def violation_for(
    relative_path: PurePosixPath, project_dir: Path, tracked: TrackedLookup
) -> str | None:
    """Return why editing this path is blocked, or None if it is allowed."""
    if is_secrets_file(relative_path):
        return "secrets files are never read or edited by the agent."
    if relative_path.name in RULE_FILES or relative_path.parts[:1] == (RULE_DIRECTORY,):
        return "the agent does not edit its own rules. Ask the owner to change them."
    in_migrations = relative_path.parent == MIGRATIONS_DIRECTORY
    if in_migrations and tracked(project_dir, relative_path):
        return (
            f"{relative_path} is an existing migration and migrations are "
            "forward-only. Write a new migration that corrects it."
        )
    return None


def check(payload: dict[str, Any], project_dir: Path, tracked: TrackedLookup) -> str | None:
    """Return the reason to block this tool call, or None to allow it."""
    tool_input = payload.get("tool_input")
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file_path, str) or not file_path:
        return "protect_paths could not find a file_path in the hook input."
    relative_path = relative_to_project(file_path, project_dir)
    if relative_path is None:
        return f"{file_path} is outside the project directory."
    return violation_for(relative_path, project_dir, tracked)


def main() -> int:
    """Read the hook payload from stdin, print a reason and exit 2 to block."""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        reason: str | None = "protect_paths received input that is not JSON."
    else:
        if isinstance(payload, dict):
            # The session's cwd can be a subdirectory; the project root is
            # what the protected paths are relative to.
            root = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or "."
            project_dir = Path(str(root))
            reason = check(payload, project_dir, is_tracked)
        else:
            reason = "protect_paths expected a JSON object."
    if reason is None:
        return 0
    print(f"Blocked by .claude/hooks/protect_paths.py: {reason}", file=sys.stderr)
    return BLOCK_EXIT_CODE


if __name__ == "__main__":
    sys.exit(main())
