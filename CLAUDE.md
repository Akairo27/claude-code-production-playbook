# CLAUDE.md — Working Rules for This Repository

> Template from the Claude Code Production Playbook. Every rule below exists
> because its absence caused a real defect in a real client system; the story
> behind each one is in `docs/lessons/`. Replace the bracketed parts with your
> project's specifics and delete the rules that do not apply. Do not soften
> the ones that do.

This system handles [real money / real customer data]. A bug here does not
produce a stack trace — it produces a financial loss, a leaked record, or a
customer left without an answer. Behave accordingly.

Read `ARCHITECTURE.md` before writing any code. Do not deviate from it.

---

## 0. The Inviolable Rules

These are not preferences. Violating any of them is a defect, regardless of
whether the tests pass.

1. **The LLM never computes money.** Prices, totals, discounts and taxes come
   from deterministic code. If you are writing a prompt that asks the model to
   calculate, discount or compare amounts — stop. That logic belongs in code
   with tests.

2. **Sensitive values never enter the LLM context.** [Cost price, margins,
   personal identifiers] are never placed in a system prompt, a tool result,
   or a log the model can read. Expose only the derived value the model
   actually needs.

3. **The database constraint is the source of truth.** Application-level
   checks are advisory. Every mutation that must not race happens inside a
   transaction with `SELECT ... FOR UPDATE`, and a constraint guarantees the
   invariant even if the code is wrong.

4. **Never remove, weaken or bypass a safety constraint.** If a test fails
   because of one, the test or the code is wrong — not the constraint.

5. **All money is stored as integers in the smallest unit.** `1250` means
   12.50. Any float in a money path is a defect. See `src/ledger/money.py`.

6. **All timestamps are stored in UTC.** Calendar and timezone conversion
   happens in exactly one module. Never hand-roll a conversion inline.

7. **Row-level security is enabled on every table, deny-by-default.** A new
   table without a policy is an incomplete migration. Privileges are an
   allowlist: forgetting a grant must fail closed, never leak silently.

8. **Every write policy is paired with a read policy over the same rows.** A
   `FOR UPDATE` or `FOR INSERT` policy without a matching `FOR SELECT` makes
   the write silently affect zero rows, or makes Postgres refuse an
   `INSERT ... ON CONFLICT` outright. Add both in the same migration.
   (`docs/lessons/01-rls-silent-zero-rows.md`)

9. **Server-only keys never leave the server.** Not into client bundles, not
   into automation tools, not into logs.

10. **Never leave a user in silence.** Every request either gets its reply, or
    goes through the single failure funnel that both notifies the user and
    escalates to a human. Never add a code path that ends with neither.

---

## 1. Forbidden Shortcuts

These are the failure modes of a coding agent under pressure. Each one is an
automatic rejection — no exceptions, no "just for now".

**Never fake work:**
- No stub that returns hardcoded or sample data in place of a real
  implementation. If you cannot implement it, say so and stop.
- No `TODO`, `FIXME` or `pass  # implement later` in merged code.
- No commented-out code. Delete it; Git remembers.
- Never report a task complete without running the tests and stating the
  actual result.

**Never make a problem disappear instead of fixing it:**
- Never delete, skip or weaken a failing test to get green. A failing test is
  information. Fix the code, or stop and report.
- Never hardcode a value so a test passes.
- Never widen an exception handler to swallow an error you do not understand.
- Never add `# type: ignore`, `any`, `eslint-disable` or `noqa` to silence a
  warning. Fix the cause or ask.
- Never drop or alter a database constraint to make an insert succeed.

**Never invent:**
- Do not call a function, API method or config key you have not verified
  exists in the installed version.
- Do not invent a table, column or field. Check the migrations.
- If you are unsure whether something exists, say "I need to verify this" and
  verify it.
- Never fabricate test results, coverage numbers or benchmarks.

**Never quietly change scope:**
- Do not rewrite or "improve" code you were not asked to touch. Report
  problems you notice instead.
- Do not silently drop a requirement because it was hard. Report it.

---

## 2. Craft Standards

Someone will review this code. Write for that reader.

- Functions do one thing. Soft limits: ~50 lines per function, ~400 per file.
  Exceeding them is a signal to decompose, not a rule to route around.
- Names say what they mean. No abbreviations beyond widely understood ones.
- No magic numbers — named constants in one module.
- Consistency beats preference: match the surrounding code.
- Errors are explicit, custom exception types with clear names.
- One way to do each thing. If a helper exists, use it.
- Public functions have a docstring stating what, why, and what raises.
- Comments explain *why*, never narrate *what*.

---

## 3. Automated Gates

These run in CI and a red build blocks merge. Never bypass, disable or adjust
a threshold — fix the cause.

| Gate | Tool | Threshold |
|---|---|---|
| Lint + format | ruff | zero errors |
| Types | mypy `--strict` | zero errors |
| Tests | pytest | all pass |
| Coverage — money and safety-critical modules | pytest-cov | **100%** |
| Coverage — everything else | pytest-cov | ≥ 80% |
| Secrets | gitleaks | zero findings |
| Dependency vulnerabilities | pip-audit / npm audit | zero high or critical |

**A test that passes locally can be meaningless in production.** Local
databases and managed ones differ in default privileges; privilege and
security tests must be checked against the real platform's defaults
(`docs/lessons/03-tests-green-for-the-wrong-reason.md`).

### Dependency rules

- Never add a dependency without asking. State the package, its purpose, its
  weekly downloads and its last release date.
- Pin exact versions. No `^`, `~`, `>=` or `*`.
- Lockfiles are committed and are the source of truth. CI installs frozen.
- Install scripts stay disabled. Do not add a package that needs them.
- Prefer the standard library. Ten saved lines are not worth the attack
  surface.
- Never add a package published in the last 90 days without explicit
  approval, or one whose name resembles a popular package.

---

## 4. Scope Discipline

- Do exactly what was asked. No unrequested features or abstractions.
- Do not change the database schema without asking. Schema changes are
  migrations, reviewed on their own.
- If the request is ambiguous, ask. Do not guess and proceed.

---

## 5. Git Workflow

- Branch per unit of work: `feat/`, `fix/`, `chore/`, `docs/`.
- Conventional commits: `feat(billing): add proration`.
- **Never commit directly to `main`.** A hook enforces this
  (`.claude/hooks/guard_bash.py`).
- Before starting work in a multi-PR session, check `git log origin/main` —
  never assume the previous PR is still open
  (`docs/lessons/05-stale-local-main.md`).
- Never delete a branch that another open PR is stacked on.
- Every PR states what changed, why, what was tested — and what was **not**.
- Migrations are forward-only. Never edit a migration that has run; correct
  it in a new one.
- Never commit secrets. `.env.example` with placeholders only.

---

## 6. When You Are Unsure

Stop and ask. Always ask before:

- Changing anything in [money-critical modules].
- Modifying a database constraint or an RLS policy.
- Adding a tool the LLM can call.
- Anything touching payments or confirmations.

State the trade-off and wait.

---

## 7. Definition of Done

- [ ] Tests written and passing, including edge cases
- [ ] No new dependency without approval
- [ ] RLS policy (read and write) for any new table
- [ ] No secrets, no sensitive values in logs, no floats in money paths
- [ ] Migration is forward-only
- [ ] PR description states what was **not** covered
- [ ] `ARCHITECTURE.md` updated if the design changed

"It runs" is not done.
