# 08 — It worked at the URL; nobody could reach it

## What happened

A new admin screen passed every test and worked when its URL was opened
directly. The walkthrough before merge clicked through the dashboard like a
real user would — and found **there was no navigation link to the screen**.

The same walkthrough settled a question the tests could not: an
`INSERT ... ON CONFLICT DO UPDATE` under row-level security was refused even
for non-conflicting inserts (see lesson 01). That was checked against the
real database on purpose, because the local run could not be trusted on it.

## The rule

- Before merge, verify as each real role, through the real UI, on a real
  environment — not by calling endpoints or typing URLs.
- When a behaviour depends on the platform (privileges, policies, defaults),
  check it on the platform, and say in the PR description which checks were
  local and which were live.
- Write down what was **not** verified. A PR that says "not yet verified
  live" is honest; one that implies it was is a liability.
