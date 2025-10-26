from __future__ import annotations


def over_daily_loss(balance: float, equity: float, max_daily_loss_eur: float) -> bool:
    """
    True als (balance - equity) > max_daily_loss_eur.
    Simpele, conservatieve guard: grote drawdown => block.
    """
    drawdown = max(balance - equity, 0.0)
    return drawdown > max_daily_loss_eur


def too_many_positions(open_positions_count: int, max_open_positions: int) -> bool:
    """
    True als huidig aantal open posities de limiet overschrijdt.
    """
    return open_positions_count >= max_open_positions
