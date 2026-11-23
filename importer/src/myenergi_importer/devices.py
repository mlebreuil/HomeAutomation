"""Device registry (data-model.md Device).

Both devices are three-phase by their clamps (discovery), not by the Zappi's `phaseSetting`.
The serial is deliberately not stored: it is not needed downstream and stays out of InfluxDB.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

DeviceStatus = Literal["reporting", "silent", "access_problem", "unknown"]
DEVICE_MEASUREMENT = "device"


class Device(BaseModel):
    model_config = ConfigDict(frozen=True)

    device: Literal["zappi", "harvi"]
    type: Literal["zappi", "harvi"]
    phases: Literal[1, 3]
    last_seen: datetime | None = None
    status: DeviceStatus = "unknown"

    @field_validator("last_seen")
    @classmethod
    def _utc(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("last_seen must be timezone-aware")
        return value.astimezone(UTC) if value else None


REGISTRY: dict[str, Device] = {
    "zappi": Device(device="zappi", type="zappi", phases=3),
    "harvi": Device(device="harvi", type="harvi", phases=3),
}


def from_status(payload: list[dict]) -> list[Device]:
    """Build Device records from a `/cgi-jstatus-*` payload (live status, one group per type)."""
    found: list[Device] = []
    for group in payload:
        for device_type, base in REGISTRY.items():
            for item in group.get(device_type, []) or []:
                last_seen = _parse_status_time(item)
                found.append(
                    base.model_copy(
                        update={
                            "last_seen": last_seen,
                            "status": "reporting" if last_seen else "unknown",
                        }
                    )
                )
    return found


def _parse_status_time(item: dict) -> datetime | None:
    """Status `dat`/`tim` are UTC (same convention as history, see findings.md)."""
    try:
        moment = datetime.strptime(f"{item['dat']} {item['tim']}", "%d-%m-%Y %H:%M:%S")
    except (KeyError, ValueError):
        return None
    return moment.replace(tzinfo=UTC)
