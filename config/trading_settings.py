from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class TradingSettings(BaseSettings):
    # --- Mode / policy defaults (UTC) ---
    # Voor FTMO_SCALP (day-trading): buiten dit venster blokkeren (overnight uit),
    # en geen weekend posities openen (vrij avond close).
    DAY_TRADE_START_H: int = 6  # 06:00 UTC
    DAY_TRADE_END_H: int = 20  # 20:00 UTC
    FRIDAY_BLOCK_AFTER_MINUTE_UTC: int = 20 * 60 + 45  # 20:45 UTC

    def resolve_account_profile(self, login: int | None, server: str | None) -> dict:
        import json

        raw = getattr(self, "ACCOUNT_PROFILES_JSON", "")
        if not raw:
            return {}
        try:
            items = json.loads(raw)
            for p in items:
                plogin = p.get("login")
                pserver = p.get("server")
                if plogin is not None and login is not None and plogin != login:
                    continue
                if pserver is not None and server is not None and pserver != server:
                    continue
                if plogin is not None and login is None:
                    continue
                if pserver is not None and server is None:
                    continue
                return p
        except Exception:
            return {}
        return {}

    # Per-account profiles (JSON string)
    ACCOUNT_PROFILES_JSON: str = ""

    # --- AUTO (FTMO) modus ---
    # AUTO_RISK_MODE:
    #   "OFF"   → gebruik alleen vaste drempel (MAX_DAILY_LOSS_AMOUNT / BASE)
    #   "FTMO"  → daglimiet = FTMO_DAILY_LOSS_PCT % van start-van-de-dag equity (per account)
    AUTO_RISK_MODE: str = "FTMO"
    FTMO_DAILY_LOSS_PCT: float = 5.0  # FTMO daily loss default ≈ 5%
    FTMO_DAY_UTC_OFFSET_MINUTES: int = 0  # daggrens = 00:00 UTC+offset; 60 = UTC+1,
    # 120 = UTC+2, etc.

    # Mogen gebruikersprofielen instellingen overschrijven?
    USER_OVERRIDES_ALLOWED: bool = True
    # Locatie voor risk-state opslag (start-of-day equity)
    RISK_STATE_PATH: str = ".risk/day_state.json"
    # --- nieuw: risk & audit ---
    MAX_DAILY_LOSS_EUR: float = 250.0  # blokkeer als (balance - equity) > limiet
    # Nieuw: generieke daily loss in basis-valuta (fallback op MAX_DAILY_LOSS_EUR)
    # Voorbeeld in .env:
    #   MAX_DAILY_LOSS_AMOUNT=1000
    #   MAX_DAILY_LOSS_BASE=EUR
    MAX_DAILY_LOSS_AMOUNT: float = 0.0
    MAX_DAILY_LOSS_BASE: str = "EUR"

    # Toestaan van traden per account type
    ALLOW_DEMO_TRADE: bool = True
    ALLOW_LIVE_TRADE: bool = True

    # Als FX-rate niet vindbaar is: fail-closed (block order) i.p.v. fail-open (limiet=0).
    FX_FAIL_CLOSED: bool = False
    MAX_OPEN_POSITIONS: int = 5  # blokkeer nieuwe orders boven dit aantal
    AUDIT_BACKEND: Literal["csv", "sqlite"] = "csv"
    AUDIT_PATH: str = "logs/trade_audit.csv"  # bij csv
    AUDIT_SQLITE_PATH: str = "logs/trade_audit.db"  # bij sqlite
    """Trading-config die alleen de benodigde velden leest en overige .env keys negeert."""

    # CCXT settings
    ccxt_exchange_id: str = "binance"
    ccxt_api_key: str | None = None
    ccxt_api_secret: str | None = None

    # Guards / risk
    trade_disable: bool = False
    max_order_notional: float = 1_000.0
    symbol_allowlist: list[str] | None = None  # bv. ["BTC/USDT","ETH/USDT"]
    max_open_positions: int | None = None
    cooldown_seconds: int = 0  # 0 = uit

    # Pydantic v2 settings
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # <<< voorkomt 'Extra inputs are not permitted'
    )

    trading_mode: Literal["sandbox", "live"] = Field(default="sandbox", alias="TRADING_MODE")
    exchange: str = Field(default="binance", alias="EXCHANGE")

    # Optioneel voor lezen/sandbox; verplicht voor live orders
    binance_api_key: str | None = Field(default=None, alias="BINANCE_API_KEY")
    binance_api_secret: str | None = Field(default=None, alias="BINANCE_API_SECRET")

    # MT5 bridge settings
    mt5_enable: bool = Field(default=False, alias="MT5_ENABLE")
    mt5_login_required: bool = Field(default=True, alias="MT5_LOGIN_REQUIRED")
    mt5_symbol_prefix: str = Field(default="", alias="MT5_SYMBOL_PREFIX")
    mt5_max_lots: float = Field(default=1.0, alias="MT5_MAX_LOTS")
    mt5_timezone: str = Field(default="Europe/Amsterdam", alias="MT5_TIMEZONE")

    @property
    def is_live(self) -> bool:
        return self.trading_mode == "live"


settings = TradingSettings()
