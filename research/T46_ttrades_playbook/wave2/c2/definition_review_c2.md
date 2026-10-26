# T46.C2 — definition review (WO#12 step 5)

Checked by the main session on the user's behalf, 2026-10-27. Sample `definition_sample_c2.csv`: 10 ifvg-only
setups from the `or` smoke run (London 2024-01..03) + 10 S6 base setups (fvg gate) in the same window, seed 1.
Each re-derived with the bars-only replica (`replica240.npz`): ifvg rows — an inverted zone of the trade's side
exists, it was created by an earlier bar's close through the gap's far edge, no close back through its original
side between inversion and S, S closes inside it, and S is NOT inside a live gating gap (so `or` adds it); fvg rows —
S closes inside the live gating gap. Plus 5 rows hand-checked on the raw candles (gap formation c1/c3, breaking bar,
bars to S). **20/20**, no definition change.

Observation (no change): inversions are used young — ages 1-35 min in the sample (median ≈ 6). "Price coming back
into the old gap from the other side" is mostly a minutes-later retest of a just-broken gap, not the "later on after
a period of consolidation" case the video also allows (the 240-min cap is rarely binding; the age-120 cousin gives
identical counts in the smoke month).
