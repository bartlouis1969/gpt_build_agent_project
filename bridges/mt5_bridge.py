from __future__ import annotations

from typing import Any

from config.trading_settings import settings
from core import risk_state
from core.audit import AuditEvent, audit_log


class _Status:
    def __init__(self) -> None:
        self.initialized: bool = False
        self.last_error: str | None = None


class MT5Bridge:
    # ---------- Helpers: account, currency & FX ----------
    def _account_info_obj(self) -> Any:
        mt5 = self._ensure_mt5()
        return None if mt5 is None else mt5.account_info()

    def _account_currency(self) -> str | None:
        info = self._account_info_obj()
        if info is None:
            return None
        ccy = getattr(info, "currency", None)
        return str(ccy) if ccy else None

    def _fx_rate(self, base: str, quote: str) -> float | None:
        """
        Haal FX rate op via MT5 ticks.
        Probeert BASEQUOTE (direct) en QUOTEBASE (indirect via 1/x).
        Voorbeeld: base=EUR, quote=USD → probeert 'EURUSD', anders 'USDEUR' en invert.
        """
        mt5 = self._ensure_mt5()
        if mt5 is None:
            return None
        base = base.upper()
        quote = quote.upper()
        symbols_to_try = [f"{base}{quote}", f"{quote}{base}"]
        for sym in symbols_to_try:
            tick = mt5.symbol_info_tick(sym)
            if tick is None:
                continue
            # Kies best beschikbare prijs (ask/bid/mid)
            price = tick.ask or tick.bid or 0.0
            price = float(price)
            if price <= 0:
                continue
            if sym == f"{base}{quote}":
                return price
            else:
                # sym == quote+base → invert
                if price == 0:
                    continue
                return 1.0 / price
        return None

    def _convert(self, amount: float, base: str, quote: str) -> float | None:
        if base.upper() == quote.upper():
            return float(amount)
        rate = self._fx_rate(base, quote)
        return None if rate is None else float(amount) * rate

    def _daily_loss_limit_in_account_ccy(
        self,
        account_ccy: str | None,
        base_amt: float | None = None,
        base_ccy: str | None = None,
    ) -> float:
        """
        Bepaal de te hanteren daily-loss limiet uit settings in account-valuta.
        Prioriteit:
          1) MAX_DAILY_LOSS_EUR (back-compat, in EUR)
          2) MAX_DAILY_LOSS_AMOUNT + MAX_DAILY_LOSS_BASE
          3) anders 0 (uit)
        Bij ontbrekende FX rate blokkeren we veilig met foutmelding elders.
        """
        acct = (account_ccy or "").upper()
        if not acct:
            return 0.0
        # Back-compat
        base_amt = float(
            base_amt if base_amt is not None else getattr(settings, "MAX_DAILY_LOSS_AMOUNT", 0.0)
        )
        if base_amt <= 0:
            return 0.0
        base_ccy = (base_ccy or getattr(settings, "MAX_DAILY_LOSS_BASE", "EUR")) or "EUR"
        acct = (account_ccy or "").upper() or "EUR"
        base_ccy = base_ccy.upper()
        if base_ccy == acct:
            return base_amt
        conv = self._convert(base_amt, base_ccy, acct)
        if conv is None:
            return -1.0 if settings.FX_FAIL_CLOSED else 0.0
        return float(conv)

    def _is_demo_account(self) -> bool | None:
        """
        Best-effort detectie van DEMO/REAL.
        - Prefer `trade_mode` i.c.m. MT5-constant `ACCOUNT_TRADE_MODE_REAL` indien beschikbaar.
        - Fallback: heuristiek via servernaam.
        Returns:
          True  ⇒ demo
          False ⇒ real
          None  ⇒ onbekend (we behandelen als veiligste interpretatie in de call-site)
        """
        mt5 = self._ensure_mt5()
        info = self._account_info_obj()
        if mt5 is None or info is None:
            return None

        mode = getattr(info, "trade_mode", None)
        real_const = getattr(mt5, "ACCOUNT_TRADE_MODE_REAL", 2)
        if mode is not None:
            try:
                return bool(mode != real_const)
            except Exception:
                pass
        server = (getattr(info, "server", "") or "").upper()
        if "DEMO" in server:
            return True
        if "REAL" in server or "LIVE" in server:
            return False
        return None

    def symbol_info(self, symbol: str) -> dict[str, Any]:
        """Return symbol_info and symbol_info_tick for troubleshooting."""
        if not self.status.initialized and not self.init():
            return {"ok": False, "error": self.status.last_error}

        mt5 = self._ensure_mt5()
        info = mt5.symbol_info(symbol)
        tick = mt5.symbol_info_tick(symbol)

        if info is None and tick is None:
            return {"ok": False, "error": "symbol not found or no data"}

        return {
            "ok": True,
            "info": None if info is None else info._asdict(),
            "tick": None if tick is None else tick._asdict(),
        }

    """MT5 bridge with lazy import so tests don't require MetaTrader5 installed."""

    def __init__(self) -> None:
        self.status = _Status()
        self._mt5 = None  # set by _ensure_mt5()

    def _ensure_mt5(self) -> Any:
        if self._mt5 is None:
            try:
                import MetaTrader5 as mt5  # type: ignore
            except Exception as e:  # pragma: no cover - env-specific
                self.status.initialized = False
                self.status.last_error = f"MetaTrader5 import failed: {e}"
                return None
            self._mt5 = mt5
        return self._mt5

    def init(self) -> bool:
        mt5 = self._ensure_mt5()
        if mt5 is None:
            return False
        try:
            ok = mt5.initialize()
            self.status.initialized = bool(ok)
            if not ok:
                self.status.last_error = "mt5.initialize() returned False"
            return self.status.initialized
        except Exception as e:  # pragma: no cover
            self.status.initialized = False
            self.status.last_error = str(e)
            return False

    def health(self) -> dict[str, Any]:
        if not self.status.initialized and not self.init():
            return {"ok": False, "error": self.status.last_error}
        mt5 = self._ensure_mt5()
        term = mt5.terminal_info()
        vers = mt5.version()
        return {
            "ok": True,
            "terminal": None if term is None else term._asdict(),
            "version": vers,
        }

    def account_info(self) -> dict[str, Any]:
        if not self.status.initialized and not self.init():
            return {"ok": False, "error": self.status.last_error}
        mt5 = self._ensure_mt5()
        info = mt5.account_info()
        if info is None:
            return {"ok": False, "error": "account_info is None"}
        d = info._asdict()
        return {
            "ok": True,
            "balance": float(d.get("balance", 0.0)),
            "equity": float(d.get("equity", 0.0)),
            "currency": d.get("currency"),
            "raw": d,
        }

    def place_market_order(self, symbol: str, side: str, volume: float) -> dict[str, Any]:
        # Kill switch
        if getattr(settings, "TRADE_DISABLE", False):
            return {"ok": False, "error": "trade disabled by settings"}

        if not self.status.initialized and not self.init():
            return {"ok": False, "error": self.status.last_error}

        req_id = "mt5-" + symbol.replace(" ", "")

        # Validate inputs
        if side not in ("buy", "sell"):
            audit_log.log(
                AuditEvent(req_id, side, symbol, volume, False, "side must be 'buy' or 'sell'")
            )
            return {"ok": False, "error": "side must be 'buy' or 'sell'"}
        if volume <= 0:
            audit_log.log(AuditEvent(req_id, side, symbol, volume, False, "volume must be > 0"))
            return {"ok": False, "error": "volume must be > 0"}

        # Daily loss guard (balance - equity > limit)
        mt5 = self._ensure_mt5()
        account = mt5.account_info()
        if account is None:
            audit_log.log(AuditEvent(req_id, side, symbol, volume, False, "account_info is None"))
            return {"ok": False, "error": "account_info is None"}

        # DEMO/LIVE guard
        is_demo = self._is_demo_account()
        if is_demo is True and not settings.ALLOW_DEMO_TRADE:
            audit_log.log(AuditEvent(req_id, side, symbol, volume, False, "demo trading blocked"))
            return {"ok": False, "error": "demo trading not allowed by settings"}
        if is_demo is False and not settings.ALLOW_LIVE_TRADE:
            audit_log.log(AuditEvent(req_id, side, symbol, volume, False, "live trading blocked"))
            return {"ok": False, "error": "live trading not allowed by settings"}

        bal = float(account.balance)
        eq = float(account.equity)
        acct_ccy = str(getattr(account, "currency", "") or "")
        login = getattr(account, "login", None)
        server = getattr(account, "server", None)
        profile = settings.resolve_account_profile(login, server)

        # Demo/live guard (profiel override → anders globale settings)
        server_str = str(server or "").lower()
        is_demo = "demo" in server_str
        allow_demo = bool(profile.get("allow_demo_trade", settings.ALLOW_DEMO_TRADE))
        allow_live = bool(profile.get("allow_live_trade", settings.ALLOW_LIVE_TRADE))
        if (is_demo and not allow_demo) or ((not is_demo) and not allow_live):
            msg = "trading not allowed for this account type (demo/live)"
            audit_log.log(AuditEvent(req_id, side, symbol, volume, False, msg))
            return {"ok": False, "error": msg}

        # Per-account overrides (vast bedrag/valuta) → leidend
        p_base_amt = (
            profile.get("max_daily_loss_amount") if settings.USER_OVERRIDES_ALLOWED else None
        )
        p_base_ccy = profile.get("max_daily_loss_base") if settings.USER_OVERRIDES_ALLOWED else None
        try:
            base_amt = float(p_base_amt) if p_base_amt is not None else None
        except Exception:
            base_amt = None
        base_ccy = str(p_base_ccy).upper() if p_base_ccy else None

        if base_amt is not None:
            lim = self._daily_loss_limit_in_account_ccy(
                acct_ccy, base_amt=base_amt, base_ccy=base_ccy
            )
            if lim < 0:
                base_ccy_val = base_ccy or getattr(settings, "MAX_DAILY_LOSS_BASE", "EUR")
                msg = f"FX rate missing for {base_ccy_val}→{acct_ccy}"
                audit_log.log(AuditEvent(req_id, side, symbol, volume, False, msg))
                return {"ok": False, "error": msg}
        else:
            # AUTO (FTMO) modus: daglimiet = % van start-van-de-dag equity
            if settings.AUTO_RISK_MODE.upper() == "FTMO":
                start_eq = risk_state.get_or_set_day_start_equity(
                    login,
                    server,
                    eq,
                    settings.FTMO_DAY_UTC_OFFSET_MINUTES,
                    settings.RISK_STATE_PATH,
                )
                lim = float(start_eq) * float(settings.FTMO_DAILY_LOSS_PCT) / 100.0
            else:
                # Backward compatible: vaste drempel uit globale settings
                lim = self._daily_loss_limit_in_account_ccy(acct_ccy)
                if lim < 0:
                    base_ccy_val = getattr(settings, "MAX_DAILY_LOSS_BASE", "EUR")
                    msg = f"FX rate missing for {base_ccy_val}→{acct_ccy}"
                    audit_log.log(AuditEvent(req_id, side, symbol, volume, False, msg))
                    return {"ok": False, "error": msg}

        if lim > 0 and (bal - eq) > lim:
            msg = f"Daily loss limit: bal={bal}, eq={eq}, lim={lim}"
            audit_log.log(AuditEvent(req_id, side, symbol, volume, False, msg))
            return {"ok": False, "error": msg}

        # Build request
        info = mt5.symbol_info(symbol)
        tick = mt5.symbol_info_tick(symbol)
        if info is None or tick is None:
            audit_log.log(
                AuditEvent(req_id, side, symbol, volume, False, "symbol info/tick missing")
            )
            return {"ok": False, "error": "symbol info/tick missing"}

        order_type = mt5.ORDER_TYPE_BUY if side == "buy" else mt5.ORDER_TYPE_SELL
        price = tick.ask if side == "buy" else tick.bid

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(volume),
            "type": order_type,
            "price": float(price) if price else 0.0,
            "deviation": 20,
            "magic": 123456,
            "comment": "api",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_FOK,
        }

        try:
            res = mt5.order_send(request)
            if res is None:
                audit_log.log(
                    AuditEvent(req_id, side, symbol, volume, False, "order_send returned None")
                )
                return {"ok": False, "error": "order_send returned None"}
            if getattr(res, "retcode", None) != mt5.TRADE_RETCODE_DONE:
                audit_log.log(
                    AuditEvent(
                        req_id,
                        side,
                        symbol,
                        volume,
                        False,
                        f"retcode={getattr(res, 'retcode', 'n/a')}",
                    )
                )
                asdict = getattr(res, "_asdict", None)
                return {"ok": False, "result": asdict() if asdict else {}}
            audit_log.log(AuditEvent(req_id, side, symbol, volume, True, "order placed"))
            asdict = getattr(res, "_asdict", None)
            return {"ok": True, "result": asdict() if asdict else {}}
        except Exception as e:  # pragma: no cover - env-specific
            audit_log.log(AuditEvent(req_id, side, symbol, volume, False, f"error: {e}"))
            return {"ok": False, "error": str(e)}
