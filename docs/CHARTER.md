# nyc-tlc-pipeline — Project Charter

**Status:** FROZEN as of 2026-12-19
**Owner:** Kevin
**Window:** 2026-12-19 → **2027-01-17 (Sunday)**, 2h/day (25 build days + 5 buffer days). The end date does not move; scope is cut instead (§4).

> Monthly NYC TLC trip files are ingested incrementally into a DuckDB warehouse, transformed and tested with dbt, orchestrated by Prefect, shipped as a Docker image through GitHub Actions, and run on a schedule in the homelab.

---

## 1. Scope

### In scope

| Layer | Deliverable | What it proves |
|---|---|---|
| Ingestion (Python) | Download a monthly Parquet file → checksum → land the raw file in `data/raw/` → load it to the `raw` schema in DuckDB. A **load log** table records month, load time, row count, file hash and status. | Idempotent, incremental loads; backfills; handling of re-published files |
| Validation | Schema and type checks at load time. Failed files move to `data/quarantine/` and are not loaded. | Failing early at the source |
| dbt | `staging` → `intermediate` → **2 marts**, with at least one incremental model | Layering, `source`/`ref`, incremental models |
| Tests | Generic tests + source freshness + **2 custom tests** | Risk-driven testing |
| Prefect | One flow: `ingest(month)` → `dbt build` → log the results. Retries, a `month` parameter for backfill, a monthly schedule | Orchestration, retries, parameterised reruns |
| Git + CI/CD | On PR: lint, pytest, `dbt build` on the fixture sample. On `main`: build the image → push to GHCR | Gated changes, versioned artifacts |
| Deploy | Docker Compose on the homelab (Prefect server + the pipeline's run process), DuckDB on a volume. Pull-based updates through a systemd timer | Something real runs on a schedule |

### Data scope
- Source: [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
- **Yellow taxi only**, **2024-01 → latest published month**, plus the taxi zone lookup CSV.
- Source-data facts (columns per year, out-of-month rows, latest month) are measured on Day 6 and recorded in note 0002, not assumed.

### Out of scope until after 2027-01-17
Dashboards · semantic layer / metrics · ML · green / FHV / HVFHV data · cloud deployment · data-contract tooling · push-based deploy / self-hosted runner · Cloudflare Tunnel · a third mart

Anything else → `docs/LATER.md`. It is not built.

---

## 2. Ownership rules

1. **This charter is frozen.** New ideas, including AI suggestions, go to `docs/LATER.md` with one line on why. Nothing in LATER is built before 2027-01-17.
2. **No unexplained code merges.** If I can't explain a line, it doesn't go in.
3. **Every test justifies itself.** Before adding a test, I write the failure it prevents in one line and see the test fail once (red), or the test is dropped.
4. **A decision note per phase.** Each phase ends with a ~150-word note in `docs/decisions/` (template: `0000-template.md`). Five notes in total: 0001 kickoff, 0002 ingestion, 0003 dbt, 0004 orchestration + deploy, 0005 retrospective.

---

## 3. Architecture

```
            ┌──────────────── GitHub ────────────────┐
  PR   ──▶  │ GitHub-hosted runner                   │
            │   ruff · pytest · dbt build (fixture)  │
  main ──▶  │ build image → GHCR                     │
            │   tags: <commit-sha>, main             │
            └────────────────────────────────────────┘
                              │  (pull only — nothing inbound)
                              ▼
            ┌──────────────── Homelab ───────────────┐
            │ systemd timer (every 15 min)           │
            │   docker compose pull                  │
            │   if image changed: up -d + smoke flow │
            │                                        │
            │ Compose: prefect-server · pipeline     │
            │          (scheduled runner) · volumes  │
            └────────────────────────────────────────┘

  Pipeline flow (Prefect):
  TLC Parquet ─▶ data/raw/ ─▶ validate ─▶ raw (DuckDB) ─▶ load log
                              └─ fail ─▶ data/quarantine/
  raw ─▶ dbt: staging ─▶ intermediate ─▶ marts (2) + tests + freshness
```

How the schedule runs (`flow.serve()` vs a worker + work pool) is decided in Phase 4 and recorded in note 0004. Both are in scope.

### File layout
- `data/raw/`: downloaded source files only (monthly Parquet, zone lookup CSV)
- `data/quarantine/`: files that failed validation
- `<project-root>/*.duckdb`: the DuckDB warehouse
- `dbt/`: the dbt project
- `deploy/`: Compose file, deploy script, systemd units, one-time install doc
- `tests/`: committed sample files used by pytest and CI (≤100 rows per file)
- `data/`, `*.duckdb`, `dbt/target/` and IDE folders are gitignored; the `tests/` sample files are committed

### Deployment constraints
- **Pull-based and automated.** The homelab pulls from GHCR on a timer. No manual SSH deploys, no self-hosted runner, no inbound exposure.
- **Image tags:** an immutable SHA tag per build plus a moving `main` tag. The homelab follows `main`.
- **Rollback:** pin a full commit SHA as `IMAGE_TAG` in `.env`; unpin it to return to `main`.
- **Deploy script:** a small systemd timer + shell script that I write (not Watchtower).
- **Done means it ran:** a deploy counts only if the smoke flow succeeds **and reaches the Prefect server** (no false green). Prefect UI run history is the evidence.

---

## 4. Timeline and gates

| Phase | Dates | Build days | Gate (must be true on `main` + homelab) |
|---|---|---|---|
| 1. Walking skeleton | Dec 19–23 | D1–D5 | **G1 · Wed Dec 23:** a merge to `main` produces a GHCR image; the homelab timer pulls it; the smoke flow run shows in the Prefect UI |
| — buffer | Dec 24–25 | — | — |
| 2. Ingestion | Dec 26–30, Jan 2–3 | D6–D12 | **G2 · Sun Jan 3:** DoD lines 1–2 proven by tests that ran red once |
| — buffer | Dec 31, Jan 1 | — | — |
| 3. dbt basics + dbt | Jan 4–9, Jan 11 | D13–D19 | **G3 · Mon Jan 11:** `dbt build` green locally and in CI on the fixture |
| — buffer | Jan 10 | — | — |
| 4. Orchestrate, deploy, ship | Jan 12–17 | D20–D25 | **G4 · Thu Jan 14:** a real run succeeds on the homelab. **Ship · Sun Jan 17** |

**Gate rule:** if a gate is missed by more than one buffer day, apply the next cut below that same day.

### Cut order if behind (first cut first)
1. `.part` cleanup on a failed download, and the zone-lookup skip check
2. Second custom dbt test (keep one)
3. Prefect schedule (keep manual parameterised runs)
4. Fixture `dbt build` in CI (keep lint + pytest)
5. Incremental dbt model (keep it as a table)

### Never cut
Idempotent month-scoped ingestion · load log · quarantine · dbt staging → marts with tests · image build to GHCR · a real run on the homelab · README

---

## 5. Definition of done (2027-01-17)

- [ ] A fresh month can be ingested, re-run without duplicates, and backfilled by parameter
- [ ] A bad file is quarantined, not loaded
- [ ] `dbt build` passes with tests and freshness checks
- [ ] Merging to `main` produces a SHA-tagged image in GHCR with no manual steps
- [ ] The homelab picks up the new image automatically, and the smoke flow and a real pipeline run succeed
- [ ] README: problem, architecture diagram, how to run, key decisions, evidence (Prefect run screenshot)
- [ ] Five decision notes in `docs/decisions/`
