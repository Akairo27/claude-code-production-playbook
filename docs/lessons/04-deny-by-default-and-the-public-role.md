# 04 — Deny-by-default, and the role you forgot existed

## What happened

The project switched from a blocklist (revoke access table by table) to an
allowlist: default privileges revoked for the client-facing roles, so every
new table is invisible until a migration grants it on purpose. Forgetting a
grant now fails closed and shows up immediately, instead of leaking quietly.

Then functions turned out to still be executable by everyone.

## Why

Two Postgres subtleties:

1. `EXECUTE` on a new function is granted to the pseudo-role `PUBLIC`, which
   every role belongs to. Revoking from the specific roles changed nothing.
2. `ALTER DEFAULT PRIVILEGES ... IN SCHEMA public REVOKE EXECUTE ... FROM
   PUBLIC` **parses, applies, and does nothing** for functions. Only the
   role-wide form (without `IN SCHEMA`) actually takes effect.

Both were found only because the result was checked empirically in
`pg_proc.proacl`, not assumed from the statement succeeding.

## The rule

- Privileges are an allowlist: revoke by default, grant per object in the
  migration that needs it.
- Revoke from `PUBLIC`, not only from named roles.
- After any privilege change, verify the actual ACL. A statement that
  succeeds is not proof that it did what you meant.
