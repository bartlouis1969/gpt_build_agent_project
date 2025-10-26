from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal

import MetaTrader5 as mt5

OrderSide = Literal["buy", "sell"]


@dataclass
class MT5Config:
    login: int
    password: str
    server: str
    path: str | None = None


def connect(cfg: MT5Config) -> None:
    if not mt5.initialize(path=cfg.path):
        raise RuntimeError(f"MT5 init failed: {mt5.last_error()}")
    if not mt5.login(cfg.login, password=cfg.password, server=cfg.server):
        raise RuntimeError(f"MT5 login failed: {mt5.last_error()}")


def ensure_symbol(symbol: str) -> None:
    if not mt5.symbol_select(symbol, True):
        raise RuntimeError(f"Symbol {symbol} not available")


def market_order(
    symbol: str,
    side: OrderSide,
    volume: float,
    sl: float | None = None,
    tp: float | None = None,
    comment: str = "ea",
) -> dict:
    order_type = mt5.ORDER_TYPE_BUY if side == "buy" else mt5.ORDER_TYPE_SELL
    price = mt5.symbol_info_tick(symbol).ask if side == "buy" else mt5.symbol_info_tick(symbol).bid
    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": order_type,
        "price": price,
        "sl": sl or 0.0,
        "tp": tp or 0.0,
        "deviation": 20,
        "magic": 20251024,
        "comment": comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_FOK,
    }
    res = mt5.order_send(request)
    if res is None:
        raise RuntimeError(f"order_send returned None: {mt5.last_error()}")
    if res.retcode != mt5.TRADE_RETCODE_DONE:
        raise RuntimeError(f"order failed: retcode={res.retcode}, comment={res.comment}")
    time.sleep(0.2)
    return {
        "order": res.order,
        "deal": res.deal,
        "price": res.price,
        "symbol": symbol,
        "volume": volume,
        "side": side,
    }


def account_info() -> dict:
    info = mt5.account_info()
    if info is None:
        raise RuntimeError(f"no account_info: {mt5.last_error()}")
    return {
        "login": info.login,
        "balance": info.balance,
        "equity": info.equity,
        "margin_free": info.margin_free,
        "currency": info.currency,
    }
