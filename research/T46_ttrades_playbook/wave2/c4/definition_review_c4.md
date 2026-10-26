# T46.C4 — definition review (WO#10)

Checked by the main session on the user's behalf, 2026-10-27. Sample `definition_sample_c4.csv` (London, 10 stale +
10 fresh, seed 1), each re-derived by a separate scan (previous clock hour's extreme, first bar of the setup's hour
beyond it) and read against "is the setup the first bar of its hour above the previous hour's high, or had the hour
already run above it?". **20/20**, no change. Note (not a bug): stale is the NORM in London — 981/1053 (93 %) of base
setups; fresh = 72 (40 of them the hour's first bar). S6's London setup is almost always a later rejection inside an
hour that already raided the previous hour.
