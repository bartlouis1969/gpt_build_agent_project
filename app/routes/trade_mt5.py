from __future__ import annotations

import os
import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Query

from bridges.mt5_bridge import MT5Bridge
from config.trading_settings import settings

try:
    from core.security import protected  # type: ignore
except Exception:

    def protected() -> None:
        return None


router = APIRouter()

_bridge = MT5Bridge()


def _ensure_enabled() -> None:
    if not settings.mt5_enable:
        raise HTTPException(status_code=403, detail="MT5 bridge disabled (set MT5_ENABLE=true).")


@router.get("/health")
def health(_: None = Depends(protected)) -> dict:
    _ensure_enabled()
    return _bridge.health()


def balance(_: None = Depends(protected)) -> dict:
    _ensure_enabled()
    info = _bridge.account_info()
    if not info.get("ok"):
        raise HTTPException(status_code=502, detail=info.get("error", "unknown MT5 error"))
    return info


_COOLDOWN_SECONDS: int = int(os.getenv("MT5_COOLDOWN_SECONDS", "2"))
_last_order: dict[str, float] = {}
_last_order_lock = threading.Lock()


def _cooldown_ok(key: str, now: float) -> bool:
    with _last_order_lock:
        last = _last_order.get(key, 0.0)
        if now - last < _COOLDOWN_SECONDS:
            return False
        _last_order[key] = now
        return True


@router.post("/market")
def market(
    symbol: str = Query(..., description="MT5 symbol, bv. EURUSD"),
    side: str = Query(..., pattern="^(buy|sell)$"),
    volume: float = Query(..., gt=0, description="Lots, bv. 0.10"),
    _dep: None = Depends(protected),
) -> dict:
    _ensure_enabled()

    # Cooldown guard (anti-burst)
    now = time.time()
    key = f"{symbol}:{side}".lower()
    if not _cooldown_ok(key, now):
        raise HTTPException(
            status_code=429,
            detail=f"Cooldown active ({_COOLDOWN_SECONDS}s) for {key}",
        )

    if settings.trade_disable:
        raise HTTPException(status_code=403, detail="Trading disabled via TRADE_DISABLE=true")

    # eenvoudige risk check (alleen lots-limiet hier; je hebt notional guard al in /trade)
    if volume > settings.mt5_max_lots:
        raise HTTPException(
            status_code=422,
            detail=f"Volume {volume} exceeds max lots {settings.mt5_max_lots}",
        )

    # optioneel: symbol prefix (sommige brokers gebruiken bijv. EURUSD.pro of EURUSD.m)
    full_symbol = f"{settings.mt5_symbol_prefix}{symbol}"

    res = _bridge.place_market_order(full_symbol, side, volume)
    if not res.get("ok"):
        raise HTTPException(status_code=502, detail=res.get("error", res))
    return res


@router.get("/symbol-info")
def symbol_info(
    symbol: str = Query(...),
    _dep: None = Depends(protected),
) -> dict:
    _ensure_enabled()
    return _bridge.symbol_info(symbol)
