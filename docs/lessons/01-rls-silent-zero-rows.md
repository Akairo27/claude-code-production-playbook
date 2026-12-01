# 01 — A write policy without a read policy silently does nothing

**Hit three times on the same project before it became a rule.**

## What happened

An admin screen updated a row through a function protected by row-level
security. The user had the right role and the `FOR UPDATE` policy matched —
yet the update affected **zero rows and raised no error**. The screen showed
success; nothing changed.

The second time it was an upsert. The third time was the broadest:
`INSERT ... ON CONFLICT DO UPDATE` was **refused outright**, even for a plain
insert with no conflict at all.

## Why

Postgres has to *see* a row before it can update it. A `FOR UPDATE` policy's
`USING` clause does not make the row visible to the statement's own `WHERE`
or to upsert conflict resolution — only a `FOR SELECT` policy does. Without
one, the target set is empty, and an empty update is not an error.

A denied `INSERT` raises an error. A denied `UPDATE` just matches nothing.
That asymmetry is what makes it silent.

## The rule

Every `FOR INSERT` or `FOR UPDATE` policy ships in the same migration as a
`FOR SELECT` policy covering the same rows.

## How it is enforced

- Rule 8 in `CLAUDE.md`, citing each occurrence so the agent understands it
  is not theoretical.
- Server actions check the affected row count, not just for a thrown error.
- Integration tests run the write as the real role and assert the row
  actually changed.
