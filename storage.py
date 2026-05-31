"""
Simple JSON-based storage for signal history and anti-spam tracking.
"""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from config import SIGNAL_COOLDOWN_HOURS

STORAGE_FILE = Path("data/signals.json")


def _load() -> dict:
    if STORAGE_FILE.exists():
        try:
            with open(STORAGE_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {"signals": [], "last_sent": {}}


def _save(data: dict):
    STORAGE_FILE.parent.mkdir(exist_ok=True)
    with open(STORAGE_FILE, "w") as f:
        json.dump(data, f, indent=2, default=str)


def can_send_signal(symbol: str, signal_type: str) -> bool:
    """Anti-spam: True if signal can be sent (not sent within cooldown hours)."""
    data = _load()
    key = f"{symbol}:{signal_type}"
    last_sent_str = data["last_sent"].get(key)
    if not last_sent_str:
        return True
    last_sent = datetime.fromisoformat(last_sent_str)
    return datetime.now() - last_sent > timedelta(hours=SIGNAL_COOLDOWN_HOURS)


def mark_signal_sent(symbol: str, signal_type: str, signal_data: dict):
    """Record that a signal was sent."""
    data = _load()
    key = f"{symbol}:{signal_type}"
    data["last_sent"][key] = datetime.now().isoformat()
    data["signals"].append({
        "symbol": symbol,
        "type": signal_type,
        "timestamp": datetime.now().isoformat(),
        **signal_data,
    })
    _save(data)


def get_recent_signals(hours: int = 24) -> list:
    """Return signals from the last N hours."""
    data = _load()
    cutoff = datetime.now() - timedelta(hours=hours)
    result = []
    for sig in data["signals"]:
        ts = datetime.fromisoformat(sig["timestamp"])
        if ts > cutoff:
            result.append(sig)
    return result


def get_weekly_signals() -> list:
    return get_recent_signals(hours=7 * 24)


def clear_old_signals(keep_days: int = 30):
    """Clean up old signal records."""
    data = _load()
    cutoff = datetime.now() - timedelta(days=keep_days)
    data["signals"] = [
        s for s in data["signals"]
        if datetime.fromisoformat(s["timestamp"]) > cutoff
    ]
    _save(data)
