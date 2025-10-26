from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from config.trading_settings import settings


def _now_utc() -> datetime:
    return datetime.now(UTC)


def _default_flags(mode: str) -> tuple[bool, bool]:
    """
    Returns (forbid_overnight, forbid_weekend) defaults per mode.
    """
    m = (mode or "").upper()
    if m == "FTMO_SCALP":
        return True, True
    if m == "FTMO_SWING":
        return False, False
    if m == "PERSONAL":
        return False, False
    # Unknown → permissive
    return False, False


def _is_weekend_block(now: datetime, forbid_weekend: bool) -> bool:
    if not forbid_weekend:
        return False
    wd = now.weekday()  # 0=Mon ... 4=Fri, 5=Sat, 6=Sun
    if wd >= 5:
        return True
    if wd == 4:  # Friday
        mins = now.hour * 60 + now.minute
        return mins >= settings.FRIDAY_BLOCK_AFTER_MINUTE_UTC
    return False


def _is_overnight_block(now: datetime, forbid_overnight: bool) -> bool:
    if not forbid_overnight:
        return False
    start_h = int(settings.DAY_TRADE_START_H)
    end_h = int(settings.DAY_TRADE_END_H)
    if start_h == end_h:
        return False
    h = now.hour
    return not (start_h <= h < end_h)


def should_block_open(profile: dict[str, Any]) -> tuple[bool, str]:
    """
    Bepaalt of een NIEUWE positie openen nu moet worden geblokkeerd.
    """
    mode = str(profile.get("account_mode", "") or "").upper()
    d_overnight, d_weekend = _default_flags(mode)

    forbid_overnight = bool(profile.get("forbid_overnight", d_overnight))
    forbid_weekend = bool(profile.get("forbid_weekend", d_weekend))

    now = _now_utc()
    if _is_weekend_block(now, forbid_weekend):
        return True, "opening blocked: weekend policy"
    if _is_overnight_block(now, forbid_overnight):
        return True, "opening blocked: overnight policy"
    return False, ""
