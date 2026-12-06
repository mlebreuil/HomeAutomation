"""Parse Zappi cloud history rows into canonical energy measurements."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from .models import Measurement, joules_to_wh

HistoryResolution = Literal["minute", "hour"]


@dataclass(frozen=True)
class HistoryParseResult:
    measurements: list[Measurement]
    dropped_house_consumption_times: tuple[datetime, ...]


class HistoryError(ValueError):
    """The cloud returned an invalid or unavailable history response."""


class HistoryUnavailable(HistoryError):
    """The cloud has no history for a requested device or date."""


def parse_history(
    payload: object, *, resolution: HistoryResolution = "minute"
) -> HistoryParseResult:
    """Parse sparse cloud rows; omitted fields in a present row represent zero energy."""
    rows = _rows(payload)
    measurements: list[Measurement] = []
    dropped_house_consumption_times: list[datetime] = []
    for row in rows:
        timestamp = _timestamp(row)
        imports = _energy(row, "imp")
        exports = _energy(row, "exp")
        generation = _energy(row, "gep")
        ev = _energy(row, "h1d") + _energy(row, "h1b")

        values = [
            ("grid_import", "total", imports),
            ("grid_export", "total", exports),
            ("generation", "total", generation),
            ("ev_charge", "total", ev),
        ]
        values.extend(
            ("grid_import", str(phase), _energy(row, f"pect{phase}")) for phase in range(1, 4)
        )
        values.extend(
            ("grid_export", str(phase), _energy(row, f"nect{phase}")) for phase in range(1, 4)
        )

        consumption = imports + generation - exports
        if consumption < 0:
            dropped_house_consumption_times.append(timestamp)
        else:
            values.append(("house_consumption", "total", consumption))

        for quantity, phase, joules in values:
            measurements.append(
                Measurement(
                    device="zappi",
                    quantity=quantity,
                    phase=phase,
                    source="cloud",
                    resolution=resolution,
                    time=timestamp,
                    energy_wh=joules_to_wh(joules),
                )
            )
    return HistoryParseResult(measurements, tuple(dropped_house_consumption_times))


def _rows(payload: object) -> list[Mapping[str, object]]:
    if isinstance(payload, list):
        candidate_rows = payload
    elif isinstance(payload, Mapping):
        if str(payload.get("status", "")) == "-14":
            raise HistoryUnavailable("history is unavailable for this device or date")
        if not any(isinstance(value, list) for value in payload.values()):
            raise HistoryError("history response contains no row list")
        candidate_rows = [
            row for value in payload.values() if isinstance(value, list) for row in value
        ]
    else:
        raise HistoryError("history response must contain rows")

    if not all(isinstance(row, Mapping) for row in candidate_rows):
        raise HistoryError("history response contains a non-object row")
    return candidate_rows


def _timestamp(row: Mapping[str, object]) -> datetime:
    try:
        return datetime(
            int(row["yr"]),
            int(row["mon"]),
            int(row["dom"]),
            int(row.get("hr", 0)),
            int(row.get("min", 0)),
            tzinfo=UTC,
        )
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise HistoryError("history row has an invalid UTC timestamp") from exc


def _energy(row: Mapping[str, object], field: str) -> float:
    value = row.get(field, 0)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HistoryError(f"history field {field} is not numeric")
    try:
        numeric = float(value)
    except OverflowError as exc:
        raise HistoryError(f"history field {field} is outside the valid range") from exc
    if not math.isfinite(numeric) or numeric < 0:
        raise HistoryError(f"history field {field} is outside the valid range")
    return numeric
