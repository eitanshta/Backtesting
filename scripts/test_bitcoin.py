"""Does the MTLS sweep strategy work on CME Bitcoin futures (BTC)? Short answer: NO.

Both reversion (trader-confirmed) and momentum directions are tested on 9 months
of BTC 1m, with NQ momentum as a control to prove the harness is sound.

Finding: BTC fails in BOTH directions (~24-26% win at 1:1, negative every month).
Not a direction problem — structural. BTC's 1m bars are huge relative to the
sweep-candle structural stop, so the tight 1R bracket gets whipsawed regardless
of side (and pessimistic same-bar SL-first punishes hard when R << bar range).
The edge is specific to deep, well-behaved index futures (NQ, ES), not universal.
Crypto would need a fundamentally different stop/target design (wider/ATR stops,
different R:R, higher timeframe) — a separate research project, not a config tweak.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.backtest_overnight import gen_fills, walk, outside_rth, SESSION_GAP_MIN


def mom_fills(bars, tick):
    """Momentum mirror of the reversion machine: close<prevlow -> SHORT
    (continuation down), close>prevhigh -> LONG. line = swept extreme;
    breakout = close beyond it; entry = retest touch; stop = opposite
    structural extreme +/- 1 tick; tp = 1R."""
    fills, state = [], None
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        if (cur.dt - prev.dt) > timedelta(minutes=SESSION_GAP_MIN) or not outside_rth(cur.dt):
            state = None
            continue
        consumed = False
        if state and state[0] == "PENDING":
            st = state[1]
            touched = (cur.h >= st["line"]) if st["side"] == "short" else (cur.l <= st["line"])
            if touched:
                fills.append({"fill_idx": i, "dt": cur.dt, "side": st["side"],
                              "entry": st["line"], "stop": st["stop"], "tp": st["tp"], "r": st["r"]})
                state = None
        if state and state[0] == "SETUP":
            st = state[1]
            st["ext"] = max(st["ext"], cur.h) if st["side"] == "short" else min(st["ext"], cur.l)
            broke = (cur.c < st["line"]) if st["side"] == "short" else (cur.c > st["line"])
            if broke:
                if st["side"] == "short":
                    stop = st["ext"] + tick; r = stop - st["line"]; tp = st["line"] - r
                else:
                    stop = st["ext"] - tick; r = st["line"] - stop; tp = st["line"] + r
                if r > 0:
                    st.update(stop=stop, r=r, tp=tp); state = ("PENDING", st)
                else:
                    state = None
                consumed = True
        if not consumed:
            if cur.c < prev.l:
                state = ("SETUP", {"side": "short", "line": cur.l, "ext": cur.h})
            elif cur.c > prev.h:
                state = ("SETUP", {"side": "long", "line": cur.h, "ext": cur.l})
    return fills


def evaluate(bars, fills, label):
    out, busy = [], -1
    for f in fills:
        if f["fill_idx"] <= busy:
            continue
        r = walk(bars, f); busy = r["exit_idx"]; out.append((f, r))
    w = sum(1 for _, r in out if r["outcome"] == "win")
    l = sum(1 for _, r in out if r["outcome"] == "loss")
    net = sum(r["rr"] for _, r in out)
    bym = defaultdict(float)
    for f, r in out:
        bym[f["dt"].strftime("%Y-%m")] += r["rr"]
    posm = sum(1 for v in bym.values() if v > 0)
    wr = w / (w + l) * 100 if (w + l) else 0
    print(f"{label:<22}: {len(out):>6} trades | {w}W/{l}L | win {wr:>5.1f}% | "
          f"net {net:>+8.1f}R | avg {net/len(out) if out else 0:>+.4f}R | months+ {posm}/{len(bym)}")


def main():
    btc = load_bars("data/BTC_1m_9mo.csv")
    print(f"BTC: {len(btc)} bars {btc[0].dt} -> {btc[-1].dt}\n")
    evaluate(btc, gen_fills(btc, tick=5.0), "BTC reversion")
    evaluate(btc, mom_fills(btc, 5.0), "BTC momentum")
    try:
        nq = load_bars("data/NQ_1m_9mo.csv")
        evaluate(nq, mom_fills(nq, 0.25), "NQ momentum (control)")
    except FileNotFoundError:
        print("(NQ control file absent)")


if __name__ == "__main__":
    main()
