from __future__ import annotations

from typing import Any

import ccxt  # type: ignore[import-untyped]

from config.trading_settings import settings


class Broker:
    """Dunne ccxt-wrapper met sandbox/live toggle."""

    def __init__(self) -> None:
        name = settings.exchange.lower()
        if not hasattr(ccxt, name):
            raise ValueError(f"Unsupported exchange: {settings.exchange}")

        klass = getattr(ccxt, name)

        kwargs: dict[str, Any] = {}
        if name == "binance":
            kwargs["apiKey"] = settings.binance_api_key or ""
            kwargs["secret"] = settings.binance_api_secret or ""

        self.exchange = klass(kwargs)

        # Sandbox indien ondersteund
        sandbox = settings.trading_mode.lower() == "sandbox"
        if hasattr(self.exchange, "set_sandbox_mode"):
            self.exchange.set_sandbox_mode(sandbox)

    def fetch_balance(self) -> dict[str, Any]:
        return self.exchange.fetch_balance()

    def create_market_order(self, symbol: str, side: str, amount: float) -> dict[str, Any]:
        if side not in {"buy", "sell"}:
            raise ValueError("side must be 'buy' or 'sell'")
        # Live = echte order; sandbox = paper indien ondersteund
        return self.exchange.create_order(symbol, "market", side, amount)
