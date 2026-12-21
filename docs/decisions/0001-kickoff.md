# 0001 - Initial Project Setup

**Date:** 2026-12-18
**Phase:** 1

## Context

30-day build (2h/day, 2026-12-19 > 2027-01-17); Scope and gates are frozen in _CHARTER.md_.
Day 1 needed a repo and tooling baseline

## Decision

### 1. Public repo from Day 1

GitHub Free has no branch protection on private repos, and this is a showcase project for public view.

### 2. Pin Python 3.12

Widest support across dbt, Prefect and DuckDB. One thing to note is that the Prefect Server Image must match this.

### 3. Dependency bounds

Bound to current major version. `>=current,<next major` via `uv add --bounds major`; `uv.lock` pins exact versions.

### 4. Ruff Lint

Default rules + `I` (imports), `B` (bugbear), `UP` (pyupgrade).

### 5. Branch Protection on Day 2

Once CI has run, so the check can be made required.

## Alternatives rejected - Private until ready for push to Public

- No branch protection on Free during the whole build if kept in private repo
- Python 3.13: dbt adapter support lags.
- Ruff `ALL`: Too noisy for a 2h/day budget.

## Consequences / Issues to look out for

- Every push is public and to verify each new sensitive path with `git check-ignore -v FILE` before committing.
- PLAN D25 becomes 'pin only' (repo is already public).
