# LATER — parked ideas

Rule: anything outside `docs/CHARTER.md` lands here, one line each. **Nothing here is built before 2027-01-17.**
Review this list only after the definition of done is met.

| Date       | Idea                                                                                      | Source (me / AI) | Why it might matter                                                                     |
| ---------- | ----------------------------------------------------------------------------------------- | ---------------- | --------------------------------------------------------------------------------------- |
| 2026-12-19 | Green / FHV / HVFHV datasets                                                              | me               | Broader coverage, multi-source joins                                                    |
| 2026-12-19 | Third mart                                                                                | me               | More analysis surface; cut to fit 30 days                                               |
| 2026-12-19 | Dashboard on top of marts                                                                 | me               | Visual demo for non-technical reviewers                                                 |
| 2026-12-19 | Push-based deploy via Cloudflare Tunnel                                                   | me               | Instant deploys, deploy status in GitHub                                                |
| 2026-12-19 | Version the zone lookup (dbt snapshot / SCD2)                                             | me               | A re-published CSV silently relabels historical trips                                   |
| 2026-12-19 | Dependabot for GitHub Actions                                                             | me               | Keeps SHA-pinned actions from going stale                                               |
| 2026-12-19 | Ruleset: require branches to be up to date before merging                                 | me               | Stops two green PRs merging into an untested combination                                |
| 2026-12-19 | Detect a push to `main` that produced no image (compare GHCR `:main` SHA with HEAD)       | me               | A dropped CI event leaves the homelab silently on an old image                          |
| 2026-12-19 | Opt out of Prefect telemetry (`PREFECT_SERVER_ANALYTICS_ENABLED=false`, `DO_NOT_TRACK=1`) | me               | Privacy default, one env line per service                                               |
| 2026-12-23 | Test an image before tagging it `main`                                                    | me               | A broken image gets the `main` tag, and the homelab pulls it before anything has run it |
| 2026-12-26 | Alert by email or Telegram bot when a file has unknown columns                              | me               | The load log records them, but someone has to look                                      |
| 2026-12-30 | Quarantine a file with the right columns but zero rows                                    | AI               | It loads as a success and replaces the month's rows with nothing                        |
| 2026-12-30 | Quarantine a file that isn't Parquet                                                      | AI               | The load fails with an error, but no log row or quarantined copy is kept                |
