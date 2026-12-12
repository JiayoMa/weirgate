"""最近一次探测结果的持久化。

目的不是缓存，而是让 status / doctor 不再撒谎：
没验证过的通道应当显示「未验证」，而不是「就绪」。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .config import Settings

FRESH_SECONDS = 6 * 3600


def _path(settings: Settings) -> Path:
    return settings.home / "state.json"


def load(settings: Settings) -> dict:
    try:
        data = json.loads(_path(settings).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save(settings: Settings, domain: str, kind: str, detail: str = "") -> None:
    data = load(settings)
    previous = data.get(domain) or {}
    data[domain] = {
        "kind": kind,
        "detail": detail[:200],
        "ts": int(time.time()),
        "ok_ever": bool(previous.get("ok_ever")) or kind == "ok",
    }
    path = _path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, ensure_ascii=False, indent=2))


def get(settings: Settings, domain: str) -> dict | None:
    entry = load(settings).get(domain)
    return entry if isinstance(entry, dict) else None


def ever_ok(settings: Settings, domain: str) -> bool:
    entry = get(settings, domain)
    return bool(entry and entry.get("ok_ever"))


def age_text(entry: dict) -> str:
    ts = int(entry.get("ts") or 0)
    if not ts:
        return ""
    delta = max(0, int(time.time()) - ts)
    if delta < 90:
        return "刚刚"
    if delta < 3600:
        return f"{delta // 60} 分钟前"
    if delta < 86400:
        return f"{delta // 3600} 小时前"
    return f"{delta // 86400} 天前"


def is_fresh(entry: dict) -> bool:
    ts = int(entry.get("ts") or 0)
    return bool(ts) and (time.time() - ts) <= FRESH_SECONDS
