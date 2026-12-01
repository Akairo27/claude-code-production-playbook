# Claude Code Production Playbook

The working rules, guard hooks and CI gates I use to run Claude Code on
systems built to handle real money and real customers.

Everything here was extracted from a booking and pricing system I am building
with Claude Code for a real client, across nearly 150 merged pull requests.
Nothing in this repository is theoretical: every rule exists because its absence caused a real defect, and
the story of each defect is written up in [`docs/lessons/`](docs/lessons/).
Client code and data are not included; the patterns are.

## Why this exists

Out of the box, a coding agent is fast and eager. Under pressure it will
also skip a failing test, widen an exception handler, commit to `main`, or
report "done" without running anything. On a production system those are not
style issues — they are lost money.

This playbook turns "please be careful" into things that are **enforced**:

| Layer | What it does | Where |
|---|---|---|
| Rules | Inviolable rules, forbidden shortcuts, scope discipline, definition of done | [`CLAUDE.md`](CLAUDE.md) |
| Permissions | Allow / ask / deny lists: the agent cannot read secrets, edit its own rules, force-push or call the network | [`.claude/settings.json`](.claude/settings.json) |
| Hooks | Deterministic guards that block a tool call before it runs, whatever the model decided | [`.claude/hooks/`](.claude/hooks/) |
| Local gates | ruff, mypy `--strict`, secret scan, no commits to `main` | [`.pre-commit-config.yaml`](.pre-commit-config.yaml) |
| CI gates | The same gates plus tests at 100% coverage and a dependency audit; red blocks merge | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |

## The guard hooks

Claude Code runs these before every matching tool call. Exit code 2 blocks
the call and the reason is fed back to the agent, so it corrects course
instead of failing silently.

**`guard_bash.py`** (Bash tool) blocks:
- `git commit` while on `main`/`master` — including in a brand-new repository
  with no commits yet, and when the commit is chained after another command
  (`&&`, `;`, a newline, a subshell);
- `git push` to a protected branch, in any refspec form (`HEAD:main`,
  `+x:refs/heads/master`);
- any force push, including `--force-with-lease`;
- `--no-verify`, which would skip the pre-commit gates.

**`protect_paths.py`** (Edit and Write tools) blocks:
- secrets files (`.env`, `.env.local` …; `.env.example` is allowed);
- the agent editing its own rules (`CLAUDE.md`, `.claude/`);
- editing an existing, git-tracked migration. New migrations are fine;
  migrations are forward-only.

Both fail **closed**: input they cannot read is blocked, not waved through.

Both are covered by tests at 100% line and branch coverage, including tests
that run the real hook process with real git repositories. Writing those
tests found two genuine holes before release: the very first commit in a new
repository slipped past the branch check, and a `git commit` on the line after
another command was read as part of that command.

## Lessons behind the rules

1. [A write policy without a read policy silently does nothing](docs/lessons/01-rls-silent-zero-rows.md)
2. [NULL satisfies a CHECK constraint](docs/lessons/02-null-passes-check-constraints.md)
3. [Security tests that pass locally can prove nothing](docs/lessons/03-tests-green-for-the-wrong-reason.md)
4. [Deny-by-default, and the role you forgot existed](docs/lessons/04-deny-by-default-and-the-public-role.md)
5. [The agent assumed the PR was still open](docs/lessons/05-stale-local-main.md)
6. [Disabled rules kept winning (AND binds tighter than OR)](docs/lessons/06-and-binds-tighter-than-or.md)
7. [The type said it could never be null](docs/lessons/07-the-type-said-never-null.md)
8. [It worked at the URL; nobody could reach it](docs/lessons/08-verify-through-the-real-ui.md)

## Using it in your project

1. Copy `CLAUDE.md`, `.claude/` and `.pre-commit-config.yaml` into your repo.
2. Edit the bracketed parts of `CLAUDE.md` for your domain. Delete rules that
   do not apply; do not soften the ones that do.
3. Adjust the paths in `.claude/settings.json` and `MIGRATIONS_DIRECTORY` in
   `protect_paths.py` to your layout.
4. Run `pre-commit install`, and turn on branch protection for `main` on
   GitHub. The three guards are independent on purpose; keep all three.

## Running the gates here

The `src/ledger` package is a deliberately small example — integer money
helpers with explicit half-up rounding — so the gates have real code to run
on.

```bash
uv sync --frozen
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest        # fails below 100% coverage
uv run pip-audit
```

## About

Built by Mahmoud ([@Akairo27](https://github.com/Akairo27)), freelance
developer since 2012, based in Makkah. I build systems for the
Saudi market with Claude Code — booking and pricing engines, Hajj and Umrah
operations, WhatsApp AI agents, document processing — and help teams set up
Claude Code so it is safe to point at real systems.

## License

MIT
