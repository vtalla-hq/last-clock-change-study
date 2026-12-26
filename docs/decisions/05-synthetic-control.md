# 5. How the synthetic control is built

The plan names the method and the donors, not the details. These were fixed before unsealing.

**Decision.**
- *Donors:* nine Ontario zones (never Northwest) and Quebec. From 2019, when Quebec starts.
- *What is matched:* each day's log demand minus the average for the same day in earlier years. Date zero is
  always a Sunday, so weekdays line up and the usual autumn rise cancels.
- *Level:* each series is centred on its 56 days before the change, since BC and Ottawa differ in size.
- *Weights:* zero or more, adding to 1, fitted on those 56 days only.
- *Holes:* a day missing any hour in any year is left out for everyone.

**Why.** It is a second opinion that depends on different assumptions. The main model gives Ontario one fixed role; here the
data picks the blend.

**Limits.** No weather terms, so a cold spell in the west alone moves it. The donors are almost all Ontario, so it
shares the main model's biggest risk. The past-years run in `docs/RESULTS.md` shows how closely the
blend followed each province before the 2025 change. Read that number before trusting the gap. It gets no p-value.

**Considered.** Matching raw daily demand: weekly cycles would dominate and the November rise would count as effect.
