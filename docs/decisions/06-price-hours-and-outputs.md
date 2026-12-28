# 6. Dear hours, and one set of result tables

**Dear hours.** Some Alberta plants cut use when power is expensive, for reasons unrelated to clocks. The plan
repeats the estimate without the top 5% of hours by price.
- The cut-off is set for each year. A single cut-off would mostly delete the years with high prices.
- The same clock hours are dropped in Ontario and in every other region, so both sides keep the same hours.
- Limit: prices may react to the clock change too, so this drops hours partly by outcome. It is a check, not a
  better estimate.

**One set of tables.** `analysis/run.py` saves six CSV files. The web page, the workbook and the Tableau files read
only those and calculate nothing, so they can't disagree.
- Every table carries a `data_label` column. Synthetic runs say so on the page, on every sheet and in every
  Tableau file. Tables with different labels are refused, because they come from different runs.
- The page is one HTML file with no outside scripts. It opens offline and has nothing to update or pay for.
- Tables live under `data/`, which git ignores. The published page, workbook and CSV files are in `site/`.

**Cost.** The page's charts are hand-written SVG: fewer features than a chart library. Tableau covers exploring.
