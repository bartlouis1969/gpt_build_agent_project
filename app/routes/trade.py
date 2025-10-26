from __future__ import annotations

import os
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query

from core.broker import Broker

router = APIRouter()


@router.get("/balance")
def get_balance() -> dict[str, Any]:
    """Haal het account/portfolio saldo op via de geselecteerde exchange."""
    try:
        broker = Broker()
        return broker.fetch_balance()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/market")
def market_order(
    symbol: str = Query(..., description="Bijv. BTC/USDT"),
    side: Literal["buy", "sell"] = Query(..., description="'buy' of 'sell'"),
    amount: float = Query(..., gt=0, description="Order hoeveelheid (positief)"),
) -> dict[str, Any]:
    """Plaats een marktorder in sandbox of live (afhankelijk van TRADING_MODE)."""
    # Kill-switch: refuse all orders if TRADE_DISABLE=true
    if os.getenv("TRADE_DISABLE", "false").lower() == "true":
        raise HTTPException(status_code=403, detail="Trading is disabled by kill-switch.")

    # Risk-guard: enforce max notional per order
    max_notional = float(os.getenv("MAX_ORDER_NOTIONAL", "1000"))  # default €1000
    # For simplicity, notional = amount for most spot pairs (BTC/USDT etc)
    if amount > max_notional:
        raise HTTPException(
            status_code=400,
            detail=f"Order amount exceeds max notional ({max_notional})",
        )

    try:
        broker = Broker()
        return broker.create_market_order(symbol=symbol, side=side, amount=amount)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
