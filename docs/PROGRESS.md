# Progress

For whoever continues this work. Trust only what you re-run.

**Seal: opened once, on 2026-12-27, from commit `993efc3`.** Result: "Too early to tell". Any later change to the plan or the
analysis goes under "Amendments" in `ANALYSIS_PLAN.md` with a date and reason, and both log entries stay.

| Step | State |
|---|---|
| A1: write `estimate_effect` and `fake_date_test` | Done. The nine tests that were skipped pass |
| A1: a new agent recomputes the estimate with its own code | Done. Largest gap 1e-11 points on made-up data and on all 19 past years. Findings 1 to 5 fixed or written into the plan before unsealing |
| Fresh re-check of the fixes and a rehearsal of `final` | Done: safe to unseal |
| A2: unseal once, run the plan | Done, fourth entry in `docs/RESULTS.md` |
| A2: a new agent recomputes the result | Running (Opus, T3 task "A2 independent review of the result") |
| Site: `dashboard/build.py` makes the public page | Built on made-up tables. After A2: `python -m dashboard.build --results data/results --out site`, delete `site/sample`, then fix wording, phone text size and the evening bar |
| Walkthrough (`docs/OWNER_TASK.md`) | Done |
| README, DEFEND, memo | Waits for A2 |
| P1: release check | Waits for the site |

## Notes
- Smart App Control on this computer blocks `pyarrow`'s files, so the analysis runs in WSL with the same lock file:
  `UV_PROJECT_ENVIRONMENT=~/lcc-venv ~/lcc-tools/uv sync --locked --group analysis`, then `~/lcc-venv/bin/python -m ...`.
- Decided before unsealing: A2 uses the tables built on 26 December (checksums in `docs/RESULTS.md`). BC, Alberta, Ontario
  and Quebec each have all 672 hours of 2 to 29 November 2026. Only keys and blanks were counted to check that:
  no blank weather or Alberta price in days -56 to 28 of 2026.
