"""T37.F wrapper: run scripts/t27_c1.py unchanged except same_bar_tp='allow' (optimistic fill-bar bound).
No engine code is changed; only the keyword passed to backtest_sim.run is overridden."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import scripts.t27_c1 as T
_orig = T.run
def _allow(bars, cfg, same_bar_tp=None, **k):
    return _orig(bars, cfg, same_bar_tp="allow", **k)
T.run = _allow
if __name__ == "__main__":
    T.main()
