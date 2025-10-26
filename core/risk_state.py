from __future__ import annotations

import json
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from config.trading_settings import settings

_lock = threading.Lock()


def _today_key(offset_minutes: int) -> str:
    now = datetime.now(UTC) + timedelta(minutes=offset_minutes)
    return now.strftime("%Y-%m-%d")


def _key(login: int | None, server: str | None) -> str:
    return f"{login or 'NA'}::{server or 'NA'}"


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(path: Path, data: dict[str, Any]) -> None:
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_or_set_day_start_equity(
    login: int | None,
    server: str | None,
    current_equity: float,
    offset_minutes: int,
    state_path: str | None = None,
) -> float:
    """
    Geeft de start-van-de-dag equity terug voor (login, server).
    Bestaat er nog geen waarde voor vandaag, dan wordt current_equity als startwaarde gezet.
    """
    path = Path(state_path or settings.RISK_STATE_PATH)
    day = _today_key(offset_minutes)
    k = _key(login, server)

    with _lock:
        data = _load(path)
        per_day: dict[str, Any] = data.get(day, {})
        if k in per_day:
            try:
                return float(per_day[k])
            except Exception:
                pass
        # set nieuw
        per_day[k] = float(current_equity)
        data[day] = per_day
        _save(path, data)
        return float(current_equity)
