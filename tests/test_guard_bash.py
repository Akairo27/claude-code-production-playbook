import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import guard_bash

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "guard_bash.py"


def payload(command: str) -> dict[str, object]:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/repo"}


def on_branch(name: str | None) -> guard_bash.BranchLookup:
    return lambda _cwd: name


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'fix'",
        "uv run pytest && git commit -am wip",
        "git -C /repo commit -m x",
    ],
)
def test_commit_on_main_is_blocked(command: str) -> None:
    reason = guard_bash.check(payload(command), on_branch("main"))
    assert reason is not None
    assert "protected branch" in reason


def test_commit_on_feature_branch_is_allowed() -> None:
    assert guard_bash.check(payload("git commit -m x"), on_branch("feat/x")) is None


def test_commit_outside_a_repository_is_left_to_the_other_gates() -> None:
    assert guard_bash.check(payload("git commit -m x"), on_branch(None)) is None


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git push origin HEAD:main",
        "git push origin +feat:refs/heads/master",
    ],
)
def test_push_to_protected_branch_is_blocked(command: str) -> None:
    assert guard_bash.check(payload(command), on_branch("feat/x")) is not None


@pytest.mark.parametrize(
    "command",
    ["git push --force origin feat/x", "git push -f", "git push --force-with-lease"],
)
def test_force_push_is_blocked(command: str) -> None:
    reason = guard_bash.check(payload(command), on_branch("feat/x"))
    assert reason is not None
    assert "Force" in reason


@pytest.mark.parametrize("command", ["git commit --no-verify -m x", "git push --no-verify"])
def test_skipping_hooks_is_blocked(command: str) -> None:
    reason = guard_bash.check(payload(command), on_branch("feat/x"))
    assert reason is not None
    assert "--no-verify" in reason


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin feat/x",
        "git status",
        "ls -la",
        "echo 'git commit on main'",
        "git",
        "git --version",
    ],
)
def test_ordinary_commands_are_allowed(command: str) -> None:
    assert guard_bash.check(payload(command), on_branch("main")) is None


@pytest.mark.parametrize(
    "bad_payload",
    [{}, {"tool_input": "git commit"}, {"tool_input": {"command": 5}}],
)
def test_unreadable_input_is_blocked(bad_payload: dict[str, object]) -> None:
    assert guard_bash.check(bad_payload, on_branch("feat/x")) is not None


def test_unbalanced_quotes_are_blocked() -> None:
    assert guard_bash.check(payload("git commit -m 'oops"), on_branch("feat/x")) is not None


def test_current_branch_reads_a_real_repository(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "trunk", str(tmp_path)], check=True)
    assert guard_bash.current_branch(str(tmp_path)) == "trunk"


def test_current_branch_outside_a_repository(tmp_path: Path) -> None:
    assert guard_bash.current_branch(str(tmp_path)) is None


def run_hook(stdin: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, cwd=cwd
    )


def test_hook_process_blocks_with_exit_code_2(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    body = json.dumps({"tool_input": {"command": "git commit -m x"}, "cwd": str(tmp_path)})
    result = run_hook(body, tmp_path)
    assert result.returncode == guard_bash.BLOCK_EXIT_CODE
    assert "Blocked by" in result.stderr


def test_hook_process_allows_with_exit_code_0(tmp_path: Path) -> None:
    result = run_hook(json.dumps(payload("git status")), tmp_path)
    assert result.returncode == 0
    assert result.stderr == ""


@pytest.mark.parametrize("stdin", ["not json", "[1, 2]"])
def test_hook_process_blocks_malformed_input(stdin: str, tmp_path: Path) -> None:
    assert run_hook(stdin, tmp_path).returncode == guard_bash.BLOCK_EXIT_CODE


def test_current_branch_without_git_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert guard_bash.current_branch("/repo") is None


def test_current_branch_on_detached_head(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    commit = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q"]
    subprocess.run([*commit, "--allow-empty", "-m", "x"], cwd=tmp_path, check=True)
    subprocess.run(["git", "checkout", "-q", "--detach"], cwd=tmp_path, check=True)
    assert guard_bash.current_branch(str(tmp_path)) is None


def run_main(stdin: str, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    monkeypatch.setattr(guard_bash, "current_branch", on_branch("main"))
    return guard_bash.main()


def test_main_blocks_and_explains(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_main(json.dumps(payload("git commit -m x")), monkeypatch) == 2
    assert "protected branch" in capsys.readouterr().err


def test_main_allows(monkeypatch: pytest.MonkeyPatch) -> None:
    assert run_main(json.dumps(payload("git status")), monkeypatch) == 0


@pytest.mark.parametrize("stdin", ["not json", "[1]"])
def test_main_blocks_malformed_input(stdin: str, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run_main(stdin, monkeypatch) == 2


@pytest.mark.parametrize(
    "command",
    [
        "git status\ngit commit -m x",
        "git status;\n\ngit commit -m x",
        "(cd sub && git commit -m x)",
        "; git commit -m x",
        "git status; git commit -m x;",
        "true |& git commit -m x",
    ],
)
def test_commit_hidden_after_another_command_is_blocked(command: str) -> None:
    assert guard_bash.check(payload(command), on_branch("main")) is not None


def test_multi_line_commit_message_on_feature_branch_is_allowed() -> None:
    command = 'git commit -m "subject\n\nbody line"'
    assert guard_bash.check(payload(command), on_branch("feat/x")) is None


def test_redirect_is_not_a_command_separator() -> None:
    assert guard_bash.check(payload("git log > log.txt"), on_branch("main")) is None
