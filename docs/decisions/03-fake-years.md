# 3. Judge the result against fake years

**Decision.** The p-value and range come from pretending each of 2007 to 2025 was the change. No default
standard errors are reported.

**Why.** The policy changed once, in the two provinces studied. The model has about 80,000 rows, but hours of a day move together
and so do the days of an odd November. Default errors treat them as separate evidence and come out far too small.

**Considered.**
- *Clustered errors:* they need many clusters. There are three provinces.
- *Bootstrap by week:* handles bad weeks, but not a whole odd November.
- *Bayesian model:* the answer would lean on a prior we'd have to defend.

**Cost.** With 19 fake years p can't go below 1/20 = 0.05, however large the effect. The code won't say "Effect
found" with fewer than 19. Fake years include 2020 and 2021; a check leaves them out.

**Also assumes** that 2026 would have been an ordinary draw from the same kind of years. If Novembers are getting less
regular, the range is too narrow.
