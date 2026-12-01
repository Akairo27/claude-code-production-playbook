# 02 — NULL satisfies a CHECK constraint

## What happened

Pricing configuration was stored as JSON bands (ranges with values), guarded
by a `CHECK` constraint that called a validation function. Malformed input —
a band missing a required key — **passed validation and was saved**.

## Why

Inside the validation function, comparing against the missing key produced
SQL `NULL` instead of `false`. Postgres treats a `CHECK` that evaluates to
`NULL` as **satisfied**. So the one input the check existed to reject was the
one it let through.

## The rule

Validation functions used in constraints must return a definite boolean:
wrap the result in `COALESCE(..., false)` and add explicit type guards for
every key you read.

A related principle came out of the same work: validate at save time
whenever no safe default exists, and fall back to a default only where one
genuinely does. A gap in a season calendar can safely fall back to the
default season; a malformed price band must be rejected.

## How it is enforced

Tests feed every malformed shape — gap, overlap, missing start, missing key,
wrong type, negative value — and assert the database refuses each one.
