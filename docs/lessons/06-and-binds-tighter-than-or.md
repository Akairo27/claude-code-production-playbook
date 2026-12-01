# 06 — Disabled rules kept winning

## What happened

Pricing rules gained an `is_active` flag so a rule could be disabled instead
of deleted. The resolver query matched rules through a chain of scope
conditions joined with `OR`. The new filter was added as one more clause in
that chain — and **disabled rules still won**.

## Why

`AND` binds tighter than `OR`. Written into the middle of an `OR` chain, the
`is_active` condition applied to one branch only.

## The rule

A filter that must apply to every row goes outside the chain:
`WHERE is_active AND ( scope_a OR scope_b OR ... )`.

## How it is enforced

A test disables a rule at each scope and asserts the resolver skips it. The
bug was caught by that test, before it shipped — which is the point of
writing the test for the behaviour, not the query.
