# Progress

For whoever continues this work. Trust only what you re-run.

**Seal: opened once, on 2026-12-27, from commit `072cf8f`.** Result: "Too early to tell". Any later change to the plan or the
analysis goes under "Amendments" in `ANALYSIS_PLAN.md` with a date and reason, and both log entries stay.

| Step | State |
|---|---|
| A1: write `estimate_effect` and `fake_date_test` | Done. The nine tests that were skipped pass |
| A1: a new agent recomputes the estimate with its own code | Done. Largest gap 1e-11 points on made-up data and on all 19 past years. Findings 1 to 5 fixed or written into the plan before unsealing |
| Fresh re-check of the fixes and a rehearsal of `final` | Done: safe to unseal |
| A2: unseal once, run the plan | Done, fourth entry in `docs/RESULTS.md` |
| A2: a new agent recomputes the result | Done. Every number reproduced to rounding, no hour-label error found. Its one real finding, that the fake years drift, is disclosed and logged |
| Site: the real report in `site/`, made by `dashboard/build.py` | Published after the A2 review |
| Walkthrough (`docs/OWNER_TASK.md`) | Done |
| README, DEFEND | Done. A Neon agent reviewed them and the page cold; its findings are fixed |
| P1: release check | Fresh clone of `488d819`: 110 passed, 41 skipped, with the excerpts still present, warehouse builds, all nine planted defects caught. gitleaks: no leaks in 36 commits. No personal data; one noreply author. Data terms: settled by publishing this copy without the excerpts |

## Notes
- Smart App Control on this computer blocks `pyarrow`'s files, so the analysis runs in WSL with the same lock file:
  `UV_PROJECT_ENVIRONMENT=~/lcc-venv ~/lcc-tools/uv sync --locked --group analysis`, then `~/lcc-venv/bin/python -m ...`.
- Decided before unsealing: A2 uses the tables built on 26 December (checksums in `docs/RESULTS.md`). BC, Alberta, Ontario
  and Quebec each have all 672 hours of 2 to 29 November 2026. Only keys and blanks were counted to check that:
  no blank weather or Alberta price in days -56 to 28 of 2026.

## Data
- No operator data is in this repository or its history. Keep it so: `tests/ingest/fixtures` is ignored, and the job that saves
  live feeds runs in the private working repository.
