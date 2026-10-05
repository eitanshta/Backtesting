"""Shared performance summary for a list of closed trades — the numbers EVERY
backtest report should show: win-rate, gross R, friction-adjusted R (commission
and commission+slippage), profit %, and $/contract.

Each trade is a dict with at least:  rr (R-multiple result), r (risk in points),
side ("long"/"short"), outcome ("win"/"loss"/"flatten").

Friction model
--------------
- commission_rt: fixed $ per round-trip, charged on EVERY trade.
- slippage_ticks: ticks of slippage on MARKET-style exits only — outcome "loss"
  (stop) and "flatten" (session/gap/max-hold). A "win" exits at the TP limit and
  does NOT slip; entries are resting limits (touch) and do NOT slip.
Friction in R for a trade = friction_$ / (r_points * point_value), so a fixed $
cost is a BIGGER R-drag on tight-stop trades — which is why a high-frequency,
small-R edge is so friction-sensitive.

profit % uses a fixed-fractional model: % ≈ net_R * risk_pct (risk_pct = % of
account risked per trade), the standard R-to-return conversion (no compounding).

Instrument defaults are MNQ ($2/pt, 0.25 tick). Override point_value=20 for NQ.
"""
from __future__ import annotations

DEFAULTS = dict(point_value=2.0, tick=0.25, commission_rt=1.04,
                slippage_ticks=1.0, risk_pct=0.5)


def _max_drawdown(seq) -> float:
    cum = peak = mdd = 0.0
    for x in seq:
        cum += x
        peak = max(peak, cum)
        mdd = max(mdd, peak - cum)
    return mdd


def summarize(trades, *, point_value=2.0, tick=0.25, commission_rt=1.04,
              slippage_ticks=1.0, risk_pct=0.5, start_balance=10000.0,
              risk_per_trade_usd=0.0, contract_cap=0) -> dict | None:
    if not trades:
        return None
    n = len(trades)
    w = sum(1 for t in trades if t["outcome"] == "win")
    l = sum(1 for t in trades if t["outcome"] == "loss")
    fl = sum(1 for t in trades if t["outcome"] == "flatten")
    win_rate = w / (w + l) * 100 if (w + l) else 0.0

    def slip_usd(t):
        # T37: a tp_fraction trade carries slip_frac = the runner's share (it exits on a stop /
        # market flatten; the target leg is a limit, no slippage) whatever its blended outcome.
        if t.get("slip_frac") is not None:
            return slippage_ticks * tick * point_value * t["slip_frac"]
        return slippage_ticks * tick * point_value if t["outcome"] in ("loss", "flatten") else 0.0

    gross_rr, comm_rr, full_rr = [], [], []
    gross_usd = net_usd = fric_usd = 0.0
    for t in trades:
        r_usd = t["r"] * point_value
        c_R = (commission_rt / r_usd) if r_usd else 0.0
        f_R = ((commission_rt + slip_usd(t)) / r_usd) if r_usd else 0.0
        gross_rr.append(t["rr"])
        comm_rr.append(t["rr"] - c_R)
        full_rr.append(t["rr"] - f_R)
        gross_usd += t["rr"] * t["r"] * point_value
        fric_usd += commission_rt + slip_usd(t)
    net_usd = gross_usd - fric_usd

    gross_R, net_comm_R, net_full_R = sum(gross_rr), sum(comm_rr), sum(full_rr)
    avg_r_pts = sum(t["r"] for t in trades) / n
    # Account simulation (fixed-fractional, NO compounding — consistent with the
    # profit% above): every trade risks risk_pct% of the STARTING balance, so the
    # year's $ P&L = net_full_R * (that fixed risk amount).
    trade_risk_usd = start_balance * risk_pct / 100.0
    end_balance = start_balance * (1.0 + net_full_R * risk_pct / 100.0)
    out = {
        "trades": n, "wins": w, "losses": l, "flats": fl, "win_rate": win_rate,
        "long_R": sum(t["rr"] for t in trades if t["side"] == "long"),
        "short_R": sum(t["rr"] for t in trades if t["side"] == "short"),
        "avg_r_pts": avg_r_pts, "avg_risk_usd": avg_r_pts * point_value,
        "start_balance": start_balance, "trade_risk_usd": trade_risk_usd,
        "end_balance": end_balance,
        "gross_R": gross_R, "net_comm_R": net_comm_R, "net_full_R": net_full_R,
        "gross_dd_R": _max_drawdown(gross_rr), "net_dd_R": _max_drawdown(full_rr),
        "gross_usd_1lot": gross_usd, "net_usd_1lot": net_usd,
        "gross_pct": gross_R * risk_pct, "net_pct": net_full_R * risk_pct,
        "risk_pct": risk_pct, "point_value": point_value,
        "commission_rt": commission_rt, "slippage_ticks": slippage_ticks,
    }
    # F1 (v0.4.2) — opt-in realistic integer-contract, CONSTANT-$ account sim. The
    # R-stream is untouched (WR/net-R/R-drawdown identical); this only re-weights
    # each trade's $ contribution so a fixed $ is risked per trade (more contracts
    # on tight-R trades, fewer on wide-R). That stops over-betting wide-R trades —
    # where the lumpy $ swings cluster — so max-$ drawdown drops ~20% vs flat-1-lot
    # for the SAME edge. Sizing/reporting only; not a strategy change. 0 = OFF.
    if risk_per_trade_usd > 0:
        def trade_usd(t, contracts):
            return (t["rr"] * t["r"] * point_value - (commission_rt + slip_usd(t))) * contracts
        cs_pnl, lot1_pnl, contracts = [], [], []
        for t in trades:
            risk_per_lot = t["r"] * point_value
            c = max(1, round(risk_per_trade_usd / risk_per_lot)) if risk_per_lot else 1
            if contract_cap:
                c = min(c, contract_cap)
            contracts.append(c)
            cs_pnl.append(trade_usd(t, c))
            lot1_pnl.append(trade_usd(t, 1))
        avg_c = sum(contracts) / n
        lot1_dd = _max_drawdown(lot1_pnl)
        # Fair (leverage-neutral) baseline: a FLAT book at the same AVERAGE size
        # (avg_c lots/trade) deploys the same total contracts, so its $ DD = avg_c ×
        # the 1-lot DD. Comparing const-$ DD to THIS isolates curve SHAPE from
        # leverage — comparing to the 1-lot DD instead would just flag the extra size.
        out.update(
            size_mode="constant_usd", risk_per_trade_usd=risk_per_trade_usd,
            contract_cap=contract_cap, cs_avg_contracts=avg_c,
            cs_end_balance=start_balance + sum(cs_pnl), cs_max_dd_usd=_max_drawdown(cs_pnl),
            lot1_end_balance=start_balance + sum(lot1_pnl), lot1_max_dd_usd=lot1_dd,
            flat_matched_dd_usd=avg_c * lot1_dd)
    return out


def format_summary(s: dict, label: str = "") -> str:
    if s is None:
        return f"{label}: no trades"
    pv = "MNQ" if s["point_value"] == 2.0 else ("NQ" if s["point_value"] == 20.0 else f"${s['point_value']}/pt")
    L = []
    if label:
        L.append(f"=== {label} ===")
    L.append(f"  trades {s['trades']}  |  {s['wins']}W/{s['losses']}L/{s['flats']}flat  "
             f"|  win-rate {s['win_rate']:.1f}%  |  avg trade size {s['avg_r_pts']:.1f}pt "
             f"(~${s['avg_risk_usd']:,.0f}/contract)")
    L.append(f"  net R    :  gross {s['gross_R']:+.1f}R   |  after commission {s['net_comm_R']:+.1f}R   "
             f"|  after comm+slippage {s['net_full_R']:+.1f}R")
    L.append(f"  profit % :  gross {s['gross_pct']:+.0f}%   |  after costs {s['net_pct']:+.0f}%   "
             f"(at {s['risk_pct']:.2f}% risk/trade, no compounding)")
    L.append(f"  $ / 1 {pv}:  gross ${s['gross_usd_1lot']:,.0f}   |  after costs ${s['net_usd_1lot']:,.0f}")
    L.append(f"  max drawdown:  gross {s['gross_dd_R']:.1f}R   |  after costs {s['net_dd_R']:.1f}R   "
             f"({s['net_dd_R']*s['risk_pct']:.0f}% of account at {s['risk_pct']:.2f}%/trade)")
    L.append(f"  long {s['long_R']:+.1f}R / short {s['short_R']:+.1f}R   "
             f"|  friction: ${s['commission_rt']:.2f} comm/RT + {s['slippage_ticks']:.1f} tick slip on stops")
    L.append(f"  account  :  start ${s['start_balance']:,.0f}  ->  end ${s['end_balance']:,.0f}   "
             f"({s['net_pct']:+.0f}%)   |  ${s['trade_risk_usd']:,.0f} risked/trade "
             f"({s['risk_pct']:.2f}% of start, fixed-fractional, no compounding)")
    if s.get("size_mode") == "constant_usd":
        matched = s["flat_matched_dd_usd"]
        dd_chg = (s["cs_max_dd_usd"] / matched - 1.0) * 100 if matched else 0.0
        cap = f", cap {s['contract_cap']}" if s.get("contract_cap") else ""
        L.append(f"  sizing   :  CONSTANT-${s['risk_per_trade_usd']:,.0f}/trade "
                 f"(avg {s['cs_avg_contracts']:.1f} contracts{cap})  ->  end ${s['cs_end_balance']:,.0f}, "
                 f"max-$ DD ${s['cs_max_dd_usd']:,.0f}  vs flat at same avg size ${matched:,.0f} "
                 f"({dd_chg:+.0f}% drawdown, same R-edge)")
    return "\n".join(L)
