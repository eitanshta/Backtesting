# Archived configs

Historical research variants (T13-T15 stacks, T19 stop-buffer comparison, T27.W1 RTH windows, the MTLS-era
filter configs). Nothing in `src/` or `scripts/` reads them. They still replay on today's code (every option
they use is a default-OFF engine option): `python scripts/t27_c1.py --cell <name> --config config/archive/<file> --keep-session --output ...`.
The current strategy is `config/current.yaml` (= S6, see `docs/VERSIONS.md`).
