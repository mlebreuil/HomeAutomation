"""Shared importer models (data-model.md Measurement), shaped by discovery.

Rules: a measurement carries exactly one value, either `power_w` (live) or `energy_wh` (cloud
history). A missing value is never turned into zero; invalid values are rejected so the caller
can drop and count them.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

Quantity = Literal["grid_import", "grid_export", "generation", "house_consumption", "ev_charge"]
Phase = Literal["1", "2", "3", "total"]
Source = Literal["live", "cloud"]
Resolution = Literal["live", "minute", "hour"]

JOULES_PER_WH = 3600.0

LIVE_MEASUREMENT = "myenergi_live"
MINUTE_MEASUREMENT = "myenergi_minute"


class Measurement(BaseModel):
    model_config = ConfigDict(frozen=True)

    device: Literal["zappi", "harvi"]
    quantity: Quantity
    phase: Phase
    source: Source
    resolution: Resolution
    time: datetime
    power_w: float | None = None
    energy_wh: float | None = None

    @field_validator("time")
    @classmethod
    def _utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware (UTC)")
        return value.astimezone(UTC)

    @field_validator("power_w", "energy_wh")
    @classmethod
    def _finite(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("value must be finite")
        return value

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.power_w is None) == (self.energy_wh is None):
            raise ValueError("exactly one of power_w or energy_wh is required")
        if self.source == "live":
            if self.power_w is None or self.resolution != "live":
                raise ValueError("live measurements carry power_w with resolution 'live'")
        else:
            if self.energy_wh is None or self.resolution == "live":
                raise ValueError("cloud measurements carry energy_wh with resolution minute/hour")
            if self.energy_wh < 0:
                raise ValueError("energy_wh cannot be negative")
        return self

    @property
    def measurement(self) -> str:
        return LIVE_MEASUREMENT if self.source == "live" else MINUTE_MEASUREMENT

    @property
    def identity(self) -> tuple[str, str, str, str, datetime]:
        """Same identity => same InfluxDB series and timestamp => a rewrite overwrites."""
        return (self.device, self.quantity, self.phase, self.source, self.time)


def joules_to_wh(joules: float) -> float:
    """Cloud history is in joules per minute (discovery); the platform stores Wh."""
    return joules / JOULES_PER_WH
