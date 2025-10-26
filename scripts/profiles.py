#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ENV_PATH = Path(".env")


def _read_env_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _write_env_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _parse_env(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _dump_env(env: dict[str, str], original_text: str) -> str:
    # Replace existing keys in-place; append new ones at end.
    lines = original_text.splitlines()
    keys_done = set()
    for i, line in enumerate(lines):
        if "=" not in line or line.strip().startswith("#"):
            continue
        k = line.split("=", 1)[0].strip()
        if k in env:
            lines[i] = f"{k}={env[k]}"
            keys_done.add(k)
    for k, v in env.items():
        if k not in keys_done:
            lines.append(f"{k}={v}")
    if not lines or lines[-1] != "":
        lines.append("")
    return "\n".join(lines)


def _get_profiles(env: dict[str, str]) -> list[dict[str, Any]]:
    raw = env.get("ACCOUNT_PROFILES_JSON", "").strip()
    if not raw:
        return []
    try:
        val = json.loads(raw)
        if isinstance(val, list):
            # normalize keys
            norm: list[dict[str, Any]] = []
            for item in val:
                if isinstance(item, dict):
                    norm.append(item)
            return norm
        return []
    except Exception:
        return []


def _set_profiles(env: dict[str, str], profiles: list[dict[str, Any]]) -> None:
    env["ACCOUNT_PROFILES_JSON"] = json.dumps(profiles, separators=(",", ":"))


def _match(p: dict[str, Any], login: int | None, server: str | None) -> bool:
    login_match = True if login is None else int(p.get("login", -1)) == login
    server_match = (
        True if server is None else (str(p.get("server") or "").strip() == str(server).strip())
    )
    return login_match and server_match


def cmd_list(args: argparse.Namespace) -> int:
    env_txt = _read_env_text(ENV_PATH)
    env = _parse_env(env_txt)
    profs = _get_profiles(env)
    if not profs:
        print("No profiles configured.")
        return 0
    for i, p in enumerate(profs, 1):
        print(f"[{i}] login={p.get('login')} server={p.get('server')} mode={p.get('account_mode')}")
        print("    ", json.dumps(p, ensure_ascii=False))
    return 0


def _preset(mode: str) -> dict[str, Any]:
    m = mode.upper()
    if m == "FTMO_SCALP":
        return {
            "account_mode": "FTMO_SCALP",
            "forbid_overnight": True,
            "forbid_weekend": True,
        }
    if m == "FTMO_SWING":
        return {
            "account_mode": "FTMO_SWING",
            "forbid_overnight": False,
            "forbid_weekend": False,
        }
    if m == "PERSONAL":
        return {
            "account_mode": "PERSONAL",
            "forbid_overnight": False,
            "forbid_weekend": False,
        }
    raise SystemExit(f"Unknown preset mode: {mode}")


def cmd_set(args: argparse.Namespace) -> int:
    if args.login is None and args.server is None:
        print(
            "Provide at least --login or --server to identify the profile.",
            file=sys.stderr,
        )
        return 2

    env_txt = _read_env_text(ENV_PATH)
    env = _parse_env(env_txt)
    profs = _get_profiles(env)

    # find existing
    found_idx: int | None = None
    for i, p in enumerate(profs):
        if _match(p, args.login, args.server):
            found_idx = i
            break

    # base profile: existing or new
    base: dict[str, Any] = profs[found_idx] if found_idx is not None else {}
    if args.login is not None:
        base["login"] = int(args.login)
    if args.server is not None:
        base["server"] = str(args.server)

    # apply mode preset (optional)
    if args.mode:
        base.update(_preset(args.mode))

    # apply optional risk knobs
    if args.max_daily_loss_amount is not None:
        base["max_daily_loss_amount"] = float(args.max_daily_loss_amount)
    if args.max_daily_loss_base is not None:
        base["max_daily_loss_base"] = str(args.max_daily_loss_base)
    if args.forbid_overnight is not None:
        base["forbid_overnight"] = bool(args.forbid_overnight)
    if args.forbid_weekend is not None:
        base["forbid_weekend"] = bool(args.forbid_weekend)

    if found_idx is None:
        profs.append(base)
    else:
        profs[found_idx] = base

    _set_profiles(env, profs)
    new_txt = _dump_env(env, env_txt)
    _write_env_text(ENV_PATH, new_txt)
    print("Profile saved.")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    env_txt = _read_env_text(ENV_PATH)
    env = _parse_env(env_txt)
    profs = _get_profiles(env)
    try:
        json.dumps(profs)
    except Exception as e:
        print(f"Invalid ACCOUNT_PROFILES_JSON: {e}", file=sys.stderr)
        return 1
    print("Profiles valid.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Manage ACCOUNT_PROFILES_JSON in .env")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("list", help="List profiles")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("set", help="Create/update a profile")
    sp.add_argument("--login", type=int, help="MT5 account login")
    sp.add_argument("--server", type=str, help="MT5 server name")
    sp.add_argument("--mode", type=str, choices=["FTMO_SCALP", "FTMO_SWING", "PERSONAL"])
    sp.add_argument("--max-daily-loss-amount", type=float, help="Absolute per-day loss in base ccy")
    sp.add_argument(
        "--max-daily-loss-base",
        type=str,
        help="Base currency for per-day loss (e.g., EUR)",
    )
    sp.add_argument(
        "--forbid-overnight",
        type=int,
        choices=[0, 1],
        help="Block opening overnight (1) or allow (0)",
    )
    sp.add_argument(
        "--forbid-weekend",
        type=int,
        choices=[0, 1],
        help="Block weekend opening (1) or allow (0)",
    )
    sp.set_defaults(func=cmd_set)

    sp = sub.add_parser("validate", help="Validate ACCOUNT_PROFILES_JSON")
    sp.set_defaults(func=cmd_validate)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    result = args.func(args)
    if isinstance(result, int):
        return result
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
