# 05 — The agent assumed the PR was still open

## What happened

Mid-session, several PRs were in flight. The agent assumed an earlier PR was
still open and **committed directly onto local `main`**. Branch protection on
GitHub rejected the push, so the remote was never at risk — but the local
`main` was left carrying a stray commit.

## Why

An agent's picture of the repository is only as fresh as the last time it
looked. In a long session with merges happening outside it, "the PR is still
open" is a guess.

## The rule

- Before starting work in a multi-PR session, read `git log origin/main`.
- Main is protected in three independent places: GitHub branch protection,
  the `no-commit-to-branch` pre-commit hook, and a Claude Code hook that
  blocks `git commit` while on `main`. Any one of them alone would have
  caught this.
