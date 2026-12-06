"""Settings and secrets, read from environment variables only (never from files in the repo)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


class ConfigError(RuntimeError):
    """A required setting is missing."""


def _required(env: dict[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"missing required environment variable {name}")
    return value


@dataclass(frozen=True)
class Settings:
    hub_serial: str = field(repr=False)
    api_key: str = field(repr=False)
    influxdb_url: str = "http://127.0.0.1:8086"
    influxdb_org: str = ""
    influxdb_token: str = field(default="", repr=False)
    timezone: str = "UTC"
    repair_days: int = 7


def load_myenergi(env: dict[str, str] | None = None) -> tuple[str, str]:
    """Return (hub serial, API key); used by discovery, which needs no InfluxDB settings."""
    env = dict(os.environ) if env is None else env
    return _required(env, "MYENERGI_HUB_SERIAL"), _required(env, "MYENERGI_API_KEY")


def load_settings(env: dict[str, str] | None = None) -> Settings:
    """Load the full settings for the importer (backfill and repair)."""
    env = dict(os.environ) if env is None else env
    serial, api_key = load_myenergi(env)
    return Settings(
        hub_serial=serial,
        api_key=api_key,
        influxdb_url=env.get("INFLUXDB_URL", "http://127.0.0.1:8086"),
        influxdb_org=_required(env, "INFLUXDB_ORG"),
        influxdb_token=_required(env, "INFLUXDB_TOKEN_IMPORTER"),
        timezone=env.get("TZ", "UTC") or "UTC",
        repair_days=int(env.get("REPAIR_DAYS", "7")),
    )
