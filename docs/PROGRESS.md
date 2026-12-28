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
| A2: a new agent recomputes the result | Done. Every number reproduced to rounding, no hour-label error found. Its one real finding, that the fake years drift, is disclosed and logged |
| Site: the real report in `site/`, made by `dashboard/build.py` | Published after the A2 review |
| Walkthrough (`docs/OWNER_TASK.md`) | Done |
| README, DEFEND | Done. A Neon agent reviewed them and the page cold; its findings are fixed |
| P1: release check | Fresh clone of `f51cb33`: 110 passed, 41 skipped (need real files), warehouse builds, all nine planted defects caught. gitleaks: no leaks in 36 commits. No personal data; one noreply author. **Open: data terms, below** |

## Notes
- Smart App Control on this computer blocks `pyarrow`'s files, so the analysis runs in WSL with the same lock file:
  `UV_PROJECT_ENVIRONMENT=~/lcc-venv ~/lcc-tools/uv sync --locked --group analysis`, then `~/lcc-venv/bin/python -m ...`.
- Decided before unsealing: A2 uses the tables built on 26 December (checksums in `docs/RESULTS.md`). BC, Alberta, Ontario
  and Quebec each have all 672 hours of 2 to 29 November 2026. Only keys and blanks were counted to check that:
  no blank weather or Alberta price in days -56 to 28 of 2026.

## For whoever makes the repo public
- **Real data is in git.** `tests/ingest/fixtures` (980 KB, since `6d9da37`) has excerpts from BC Hydro, AESO, IESO, Hydro-Quebec,
  Statistics Canada and ECCC. The `raw-live` branch has whole live files, which a bot adds to every 6 hours. Terms are in
  `docs/DATA_SOURCES.md`: AESO's may not allow cut-down copies, and BC Hydro's weren't readable. This needs a decision before the repo
  goes public. Options: accept it with the notices; move `raw-live` to its own private repo; or publish a copy without the
  fixtures and their history.
