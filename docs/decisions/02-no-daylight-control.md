# 2. No daylight control

**Decision.** Sunrise and sunset are not in the model. The project brief asked for them.

**Why.** The policy works by moving sunlight against the clock. Holding light fixed at each clock hour would remove the
path being measured and push the estimate toward zero. The ordinary loss of light in November is the same every
year, so `province x after x hour` already covers it.

**How it's kept out.** The warehouse table has two sunrise and sunset columns for describing results.
`analysis/panel.py` never loads them, and a test checks the list of columns the model gets.

**Considered.** Daylight by solar time, not clock time. It hardly differs between years on the same date, so it
adds nothing to the terms already there.

**Cost.** Cloud cover isn't covered. A darker November than usual in one province adds noise.
