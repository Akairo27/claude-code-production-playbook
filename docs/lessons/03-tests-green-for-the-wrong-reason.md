# 03 — Security tests that pass locally can prove nothing

**The most expensive kind of bug: false confidence.**

## What happened

Two tables were documented as append-only, and tests asserted that the
application's database role could not `UPDATE` or `DELETE` them. The tests
were green.

A manual privilege audit against the managed database showed the role
**still held full UPDATE and DELETE** on both tables. The managed platform
grants broad privileges by default at table creation; the migrations granted
`SELECT` and `INSERT` explicitly but never revoked the rest.

The tests passed locally for an entirely different reason: the local
Postgres simply had different default grants.

## Why

A privilege test only means something against the same default ACL the real
platform applies. Local and managed Postgres differ there, so a green local
run was measuring the wrong database.

## The rule

- Revoke explicitly; never rely on not having granted something.
- Privilege tests run against a recorded baseline of the real platform's
  default ACL, and a CI gate verifies that baseline still matches a real,
  never-migrated reference project. If the platform changes its defaults,
  the build goes red instead of the tests quietly lying.

## How it is enforced

A dedicated CI step compares the baseline file with the reference project on
every change to migrations or to the baseline itself.
