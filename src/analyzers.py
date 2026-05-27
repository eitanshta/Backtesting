"""Custom backtrader analyzers for the MTLS backtester.

`EquityCurveAnalyzer` records per-bar equity/cash/position-value/drawdown — the
data source for runs/<timestamp>/equity.csv (spec §8.2).

MFE/MAE per-trade tracking lives on the strategy (it has the entry/exit context
in its trade-record dict). Funnel counters likewise live on the strategy and
are read directly by the reporter at run-end.
"""
from __future__ import annotations

import backtrader as bt


class EquityCurveAnalyzer(bt.Analyzer):
    """Per-bar equity snapshot. Emitted via get_analysis() as a list of dicts."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict] = []
        self._peak_equity: float = float("-inf")

    def next(self) -> None:
        equity = float(self.strategy.broker.getvalue())
        cash = float(self.strategy.broker.get_cash())
        position_value = equity - cash
        if equity > self._peak_equity:
            self._peak_equity = equity
        drawdown_pct = (
            (equity / self._peak_equity - 1) * 100 if self._peak_equity > 0 else 0.0
        )
        self.rows.append(
            {
                "datetime": self.strategy.data.datetime.datetime(0),
                "equity": round(equity, 2),
                "cash": round(cash, 2),
                "position_value": round(position_value, 2),
                "drawdown_pct": round(drawdown_pct, 4),
                "position_open": int(self.strategy.position.size != 0),
            }
        )

    def get_analysis(self) -> list[dict]:
        return self.rows
