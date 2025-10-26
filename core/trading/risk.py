from __future__ import annotations

from math import floor


def lot_size(
    balance: float,
    risk_per_trade: float,
    stop_pips: float,
    pip_value_per_lot: float,
) -> float:
    risk_eur = balance * risk_per_trade
    lots = risk_eur / max(stop_pips * pip_value_per_lot, 1e-9)
    return floor(lots * 100) / 100.0
