# T47 — Volume profile (playlist knowledge base + measuring tool)

- `KNOWLEDGE_BASE.md` — the method: concepts, profiles/time windows, context rules, setup catalogue,
  management, claimed results + caveats, and how each concept is measured (with robustness numbers).
- `TEST_IDEAS.md` — VP1-VP15 candidate tests mapped onto S6 (role, causal definition, cousin, stage, prior).
- `src/volume_profile.py` (+ `tests/test_volume_profile.py`) — the tool: profiles, VAH/POC/VAL, HVN/LVN
  + edges, shape, VWAP bands, confluence, roll handling. Research only; the engine does not use it.
- `sample_levels.py` → `sample_levels.txt` — definition sample on real NQ bars + roll list +
  allocation-sensitivity check (reads no outcomes).
- `playlist.txt`, `transcripts/` — the 30 source transcripts (auto-captions, timestamped every ~30 s).
