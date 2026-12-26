# 5. How the synthetic control is built

The plan names the method and the donors, not the details. These were fixed before unsealing.

**Decision.**
- *Donors:* nine Ontario zones (never Northwest) and Quebec. From 2019, when Quebec starts.
- *What is matched:* each day's log demand minus the average for the same day in earlier years. Date zero is
  always a Sunday, so weekdays line up and the usual autumn rise cancels.
- *Weather:* each region's usual response to heating degrees, learned from earlier years only, is removed.
- *Level:* each series is centred on its 56 days before the change, since BC and Ottawa differ in size.
- *Weights:* zero or more, adding to 1, fitted on those 56 days only.
- *Holes:* a day missing any hour in any year is left out for everyone.

**Why.** It is a second opinion that depends on different assumptions. The main model gives Ontario one fixed role; here the
data picks the blend.

**Limits.** It is too rough to see an effect of 1 or 2%. Tried on 2025, when BC and Alberta both changed clocks and the gap
should be near zero, it gave -3.50% for BC and -2.76% for Alberta (`python -m analysis.run past`, second entry in
`docs/RESULTS.md`). So only a large disagreement with the main model means much. The donors are almost all Ontario, so
it also shares the main model's biggest risk. It gets no p-value.

**Changed once.** The version without weather gave -7.04% and -3.67% for 2025 (first entry in the log). The
heating step was added because of that, before any 2026 demand was used. No other version was tried.

**Considered.** Matching raw daily demand: weekly cycles would dominate and the November rise would count as effect.
