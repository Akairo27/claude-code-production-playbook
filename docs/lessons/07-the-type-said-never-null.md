# 07 — The type said it could never be null

## What happened

During live verification against real data, an admin page returned a 500 for
every visitor. A new feature allowed a configuration field to be `NULL`
("inherit from the parent rule"), but the page guarded against the *row* being
missing, not the *field* being null.

The TypeScript type declared the field non-nullable, so `tsc --strict` was
blind to it. All gates were green.

## Why

A type is a claim about the data. When the schema changes and the type does
not, the compiler checks the code against a world that no longer exists.

## The rule

- Fix at the root: correct the type first, then let the compiler find every
  place that was wrong.
- Every bug fix ships with a regression test that is **proven to fail before
  the fix** (stash the fix, run the test, see it red, restore). A test that
  was never red has not shown it can catch anything.
- Verify against real data through the real UI before merging changes that
  alter what data can look like.
