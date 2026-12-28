# 4. Keep November 2026 sealed until the code is finished

**Decision.** The loader drops every row after 31 October 2026 while reading the file. Only the literal value
`unseal=True` turns that off. The final command refuses to unseal until the model's code finds an effect planted in
made-up data.

**Why.** Seeing the answer while choosing the method makes it easy to pick the version that looks best, even
honestly. The plan was committed first; the seal makes it harder to break by accident.

**Considered.** Leaving the rows out of the warehouse. Its tests need counts, gaps and timestamps for those months, so the
rows have to be there. An encrypted file was more machinery than one person's project needs.

**Cost.** It stops accidents, not intent: anyone can read the parquet file directly. The evidence is the commit
order and the results log, which only gets added to.

**What had been seen.** A few raw rows, listed in `docs/DATA_SOURCES.md`.

**Opened** once, on 2026-12-27, from commit `993efc3`, after two reviews by agents that hadn't written the code.
