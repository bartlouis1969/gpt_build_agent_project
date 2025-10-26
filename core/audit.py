from __future__ import annotations

import csv
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AuditEvent:
    req_id: str
    side: str
    symbol: str
    volume: float
    ok: bool
    message: str
    ts: float | None = None  # epoch seconds


class _Audit:
    """Tiny CSV-backed audit logger with readback helpers."""

    def __init__(self, path: str | None = None) -> None:
        env_path = os.getenv("AUDIT_CSV_PATH")
        self.path = Path(path or env_path or "audit.csv")
        self._lock = threading.Lock()
        # Ensure parent exists
        if self.path.parent and not self.path.parent.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
        # Ensure header
        if not self.path.exists():
            with self.path.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["ts", "req_id", "side", "symbol", "volume", "ok", "message"])

    def log(self, ev: AuditEvent) -> None:
        ts = ev.ts if ev.ts is not None else time.time()
        with self._lock, self.path.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    f"{ts:.6f}",
                    ev.req_id,
                    ev.side,
                    ev.symbol,
                    f"{ev.volume:.8f}",
                    "1" if ev.ok else "0",
                    ev.message,
                ]
            )

    def read_latest(
        self,
        limit: int = 50,
        offset: int = 0,
        since: float | None = None,
        until: float | None = None,
    ) -> list[AuditEvent]:
        if not self.path.exists():
            return []
        with self._lock, self.path.open("r", newline="", encoding="utf-8") as f:
            rdr = csv.DictReader(f)
            rows: list[AuditEvent] = []
            for r in rdr:
                try:
                    ts = float(r.get("ts") or "0")
                    ok = (r.get("ok") or "0") == "1"
                    ev = AuditEvent(
                        req_id=r.get("req_id") or "",
                        side=r.get("side") or "",
                        symbol=r.get("symbol") or "",
                        volume=float(r.get("volume") or "0"),
                        ok=ok,
                        message=r.get("message") or "",
                        ts=ts,
                    )
                    rows.append(ev)
                except Exception:
                    # skip malformed line
                    continue

            def keep(ev: AuditEvent) -> bool:
                if since is not None and ev.ts is not None and ev.ts < since:
                    return False
                return not (until is not None and ev.ts is not None and ev.ts > until)

            filtered = [ev for ev in rows if keep(ev)]
            return filtered[max(0, offset) : max(0, offset) + max(0, limit)]


audit_log = _Audit()
__all__ = ["AuditEvent", "audit_log"]
