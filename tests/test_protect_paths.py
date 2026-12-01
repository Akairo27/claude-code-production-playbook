import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

import pytest

import protect_paths

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "protect_paths.py"
PROJECT = Path("/repo")


def payload(file_path: str) -> dict[str, object]:
    return {"tool_name": "Edit", "tool_input": {"file_path": file_path}}


def tracked(answer: bool) -> protect_paths.TrackedLookup:
    return lambda _project, _path: answer


@pytest.mark.parametrize("path", [".env", ".env.local", "config/.env.production"])
def test_secrets_files_are_blocked(path: str) -> None:
    reason = protect_paths.check(payload(path), PROJECT, tracked(False))
    assert reason is not None
    assert "secrets" in reason


def test_env_example_is_allowed() -> None:
    assert protect_paths.check(payload(".env.example"), PROJECT, tracked(False)) is None


@pytest.mark.parametrize("path", ["CLAUDE.md", "/repo/CLAUDE.md", ".claude/settings.json"])
def test_agent_rules_are_blocked(path: str) -> None:
    reason = protect_paths.check(payload(path), PROJECT, tracked(False))
    assert reason is not None
    assert "own rules" in reason


def test_existing_migration_is_blocked() -> None:
    reason = protect_paths.check(payload("db/migrations/0003_x.sql"), PROJECT, tracked(True))
    assert reason is not None
    assert "forward-only" in reason


def test_new_migration_is_allowed() -> None:
    assert protect_paths.check(payload("db/migrations/0004_y.sql"), PROJECT, tracked(False)) is None


def test_ordinary_source_file_is_allowed() -> None:
    assert protect_paths.check(payload("src/ledger/money.py"), PROJECT, tracked(True)) is None


def test_path_outside_project_is_blocked() -> None:
    reason = protect_paths.check(payload("../elsewhere/file.py"), PROJECT, tracked(False))
    assert reason is not None
    assert "outside" in reason


@pytest.mark.parametrize(
    "bad_payload", [{}, {"tool_input": None}, {"tool_input": {"file_path": ""}}]
)
def test_unreadable_input_is_blocked(bad_payload: dict[str, object]) -> None:
    assert protect_paths.check(bad_payload, PROJECT, tracked(False)) is not None


def make_repo_with_migration(root: Path) -> PurePosixPath:
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    migration = root / "db" / "migrations" / "0001_init.sql"
    migration.parent.mkdir(parents=True)
    migration.write_text("select 1;\n")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    return PurePosixPath("db/migrations/0001_init.sql")


def test_is_tracked_against_a_real_repository(tmp_path: Path) -> None:
    relative = make_repo_with_migration(tmp_path)
    assert protect_paths.is_tracked(tmp_path, relative) is True
    assert protect_paths.is_tracked(tmp_path, PurePosixPath("db/migrations/0002.sql")) is False


def run_hook(stdin: str, project: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    return subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, env=env
    )


def test_hook_process_blocks_editing_a_tracked_migration(tmp_path: Path) -> None:
    relative = make_repo_with_migration(tmp_path)
    result = run_hook(json.dumps(payload(str(tmp_path / relative))), tmp_path)
    assert result.returncode == protect_paths.BLOCK_EXIT_CODE
    assert "forward-only" in result.stderr


def test_hook_process_allows_a_source_file(tmp_path: Path) -> None:
    result = run_hook(json.dumps(payload("src/app.py")), tmp_path)
    assert result.returncode == 0


@pytest.mark.parametrize("stdin", ["not json", '"text"'])
def test_hook_process_blocks_malformed_input(stdin: str, tmp_path: Path) -> None:
    assert run_hook(stdin, tmp_path).returncode == protect_paths.BLOCK_EXIT_CODE


def test_is_tracked_without_git_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert protect_paths.is_tracked(PROJECT, PurePosixPath("db/migrations/1.sql")) is False


def run_main(stdin: str, project: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project))
    return protect_paths.main()


def test_main_blocks_and_explains(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_main(json.dumps(payload(".env")), tmp_path, monkeypatch) == 2
    assert "secrets" in capsys.readouterr().err


def test_main_allows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert run_main(json.dumps(payload("src/a.py")), tmp_path, monkeypatch) == 0


def test_main_falls_back_to_payload_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    body = {**payload("CLAUDE.md"), "cwd": str(tmp_path)}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(body)))
    assert protect_paths.main() == 2


@pytest.mark.parametrize("stdin", ["not json", "[1]"])
def test_main_blocks_malformed_input(
    stdin: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run_main(stdin, tmp_path, monkeypatch) == 2
