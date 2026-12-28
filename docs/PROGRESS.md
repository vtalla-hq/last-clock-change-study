# Progress

For whoever continues this work. Trust only what you re-run.

**Seal: closed.** Nobody uses `--unseal`, passes `unseal=True`, or plots, averages or models demand after 31 October 2026
until A1 is reviewed, committed and pushed.

| Step | State |
|---|---|
| A1: write `estimate_effect` and `fake_date_test` | Done. The nine tests that were skipped pass |
| A1: a new agent recomputes the estimate with its own code | Done. Largest gap 1e-11 points on made-up data and on all 19 past years. Findings 1 to 5 fixed or written into the plan before unsealing |
| A2: unseal once, run the plan, publish | Waits for A1 |
| Site: `dashboard/build.py` becomes the public page, built on made-up tables | Running (Neon, T3 task "Last Clock Change: report page"), uncommitted |
| README, DEFEND, walkthrough | Waits for A2 |
| P1: release check | Waits for the site |

## Notes
- Smart App Control on this computer blocks `pyarrow`'s files, so the analysis runs in WSL with the same lock file:
  `UV_PROJECT_ENVIRONMENT=~/lcc-venv ~/lcc-tools/uv sync --locked --group analysis`, then `~/lcc-venv/bin/python -m ...`.
- Decided before unsealing: A2 uses the tables built on 26 December (checksums in `docs/RESULTS.md`). BC, Alberta, Ontario
  and Quebec each have all 672 hours of 2 to 29 November 2026. Only keys and blanks were counted to check that:
  no blank weather or Alberta price in days -56 to 28 of 2026.
