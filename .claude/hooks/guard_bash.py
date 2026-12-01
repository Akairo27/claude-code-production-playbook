#!/usr/bin/env python3
"""PreToolUse hook for the Bash tool: block git operations that skip review.

Blocks, with the reason fed back to Claude:
  * ``git commit`` while the current branch is protected (lesson 05);
  * ``git push`` that names a protected branch;
  * any force push (``--force``, ``-f``, ``--force-with-lease``);
  * ``--no-verify`` on commit or push, which skips the pre-commit gates.

Claude Code sends the tool call as JSON on stdin. Exit code 2 blocks the call
and shows stderr to Claude; exit code 0 lets it through. Input the hook cannot
read is blocked too: a guard that fails open is not a guard.
"""

from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from typing import Any

PROTECTED_BRANCHES = frozenset({"main", "master"})
FORCE_FLAGS = frozenset({"--force", "-f", "--force-with-lease"})
SHELL_PUNCTUATION = "();<>|&\n"
# shlex glues adjacent punctuation into one token (";\n", "&&", "|&"), so a
# token is a separator if it is all punctuation and contains any of these.
SEPARATOR_CHARACTERS = frozenset(";|&\n()")
BLOCK_EXIT_CODE = 2

BranchLookup = Callable[[str], str | None]


def current_branch(cwd: str) -> str | None:
    """Return the checked-out branch in ``cwd``, or None outside a repo.

    ``symbolic-ref`` rather than ``rev-parse --abbrev-ref HEAD``: the latter
    fails in a repository with no commits yet, which would let the very first
    commit land on main unchallenged. A detached HEAD also returns None.
    """
    git = shutil.which("git")
    if git is None:
        return None
    try:
        result = subprocess.run(
            [git, "symbolic-ref", "--short", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None


def is_separator(token: str) -> bool:
    """True for a punctuation-only token that ends one command and starts the next."""
    return set(token) <= set(SHELL_PUNCTUATION) and bool(SEPARATOR_CHARACTERS & set(token))


def split_commands(command: str) -> Iterator[list[str]]:
    """Yield each simple command in a shell line as a list of words.

    A newline separates commands just like ``;``, so it is lexed as
    punctuation rather than whitespace — otherwise ``git status`` followed by
    ``git commit`` on the next line would read as one ``git status`` call.
    Newlines inside quotes (a multi-line commit message) stay in the word.
    """
    lexer = shlex.shlex(command, posix=True, punctuation_chars=SHELL_PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    words: list[str] = []
    for token in lexer:
        if is_separator(token):
            if words:
                yield words
            words = []
        else:
            words.append(token)
    if words:
        yield words


def git_subcommand(words: list[str]) -> tuple[str, list[str]] | None:
    """Return ``(subcommand, args)`` if ``words`` is a git invocation."""
    if not words or words[0] != "git":
        return None
    rest = words[1:]
    while rest and rest[0].startswith("-"):
        # Global options such as `-C path` take a value; skip both.
        takes_value = rest[0] in {"-C", "-c"}
        rest = rest[2:] if takes_value else rest[1:]
    if not rest:
        return None
    return rest[0], rest[1:]


def names_protected_branch(args: list[str]) -> bool:
    """True if a push refspec targets a protected branch."""
    for arg in args:
        target = arg.split(":")[-1].removeprefix("+").removeprefix("refs/heads/")
        if target in PROTECTED_BRANCHES:
            return True
    return False


def violation_for(words: list[str], cwd: str, branch_lookup: BranchLookup) -> str | None:
    """Return why one simple command is blocked, or None if it is allowed."""
    parsed = git_subcommand(words)
    if parsed is None:
        return None
    subcommand, args = parsed
    if subcommand in {"commit", "push"} and "--no-verify" in args:
        return "--no-verify skips the pre-commit gates. Fix what they report instead."
    if subcommand == "commit":
        branch = branch_lookup(cwd)
        if branch in PROTECTED_BRANCHES:
            return (
                f"You are on '{branch}'. Never commit to a protected branch: "
                "create a feat/, fix/, chore/ or docs/ branch first."
            )
    if subcommand == "push":
        if FORCE_FLAGS.intersection(args):
            return "Force pushes are not allowed. Push a new commit instead."
        if names_protected_branch(args):
            return "Never push to a protected branch. Open a pull request."
    return None


def check(payload: dict[str, Any], branch_lookup: BranchLookup) -> str | None:
    """Return the reason to block this tool call, or None to allow it."""
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return "guard_bash could not find a command in the hook input."
    cwd = str(payload.get("cwd") or ".")
    try:
        commands = list(split_commands(command))
    except ValueError:
        return "guard_bash could not parse this command (unbalanced quotes?)."
    for words in commands:
        reason = violation_for(words, cwd, branch_lookup)
        if reason is not None:
            return reason
    return None


def main() -> int:
    """Read the hook payload from stdin, print a reason and exit 2 to block."""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        reason: str | None = "guard_bash received input that is not JSON."
    else:
        reason = (
            check(payload, current_branch)
            if isinstance(payload, dict)
            else "guard_bash expected a JSON object."
        )
    if reason is None:
        return 0
    print(f"Blocked by .claude/hooks/guard_bash.py: {reason}", file=sys.stderr)
    return BLOCK_EXIT_CODE


if __name__ == "__main__":
    sys.exit(main())
