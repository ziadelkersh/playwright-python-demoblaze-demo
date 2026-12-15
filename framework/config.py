"""The single configuration seam.

Every value a run can need is read here, once, from an environment variable with a
default. Nothing else in the project reads os.environ, and no test hardcodes a URL,
a timeout or test data.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    base_url: str = os.environ.get("BASE_URL", "https://www.demoblaze.com")
    headless: bool = os.environ.get("HEADLESS", "true").lower() != "false"
    action_timeout_ms: int = _int("ACTION_TIMEOUT_MS", 10_000)
    expect_timeout_ms: int = _int("EXPECT_TIMEOUT_MS", 5_000)
    healing_timeout_ms: int = _int("HEALING_TIMEOUT_MS", 10_000)
    browser: str = os.environ.get("BROWSER", "chromium")
    is_ci: bool = bool(os.environ.get("CI"))


config = Config()
