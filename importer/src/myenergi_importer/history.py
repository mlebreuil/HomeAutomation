"""Parse Zappi cloud history rows into canonical energy measurements."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from .models import Measurement, joules_to_wh

HistoryResolution = Literal["minute", "hour"]


# Day-level plausibility: a day needs enough rows before we judge it.
MIN_ROWS_FOR_DAY_CHECK = 60
# Exported energy may exceed import + generation by this fraction (clamp skew) before the
# day's generation is judged "not measured".
DAY_EXPORT_TOLERANCE = 0.02
# A row whose derived consumption is negative by less than this fraction of max(imp, exp)
# is clamp timing skew and is treated as 0.
ROW_NEGATIVE_TOLERANCE = 0.02


@dataclass(frozen=True)
class HistoryParseResult:
    measurements: list[Measurement]
    dropped_house_consumption_times: tuple[datetime, ...]
    generation_unreliable: bool = False
    suppressed_rows: int = 0
    clamped_house_consumption_rows: int = 0


class HistoryError(ValueError):
    """The cloud returned an invalid or unavailable history response."""


class HistoryUnavailable(HistoryError):
    """The cloud has no history for a requested date."""


def parse_history(
    payload: object, *, resolution: HistoryResolution = "minute"
) -> HistoryParseResult:
    """Parse sparse cloud rows; omitted fields in a present row represent zero energy.

    Generation and derived house consumption are only written when the day is plausible.
    If exports exceed imports plus generation over the whole day, the generation clamp was
    not measuring (FR-007): generation and consumption are skipped for that day, never
    written as zero. Grid import/export and EV energy are measured directly and kept.
    """
    parsed_rows = []
    for row in _rows(payload):
        parsed_rows.append(
            (
                _timestamp(row),
                _energy(row, "imp"),
                _energy(row, "exp"),
                _energy(row, "gep"),
                _energy(row, "h1d") + _energy(row, "h1b"),
                row,
            )
        )

    total_imp = sum(r[1] for r in parsed_rows)
    total_exp = sum(r[2] for r in parsed_rows)
    total_gep = sum(r[3] for r in parsed_rows)
    unreliable = len(parsed_rows) >= MIN_ROWS_FOR_DAY_CHECK and total_exp > (
        total_imp + total_gep
    ) * (1 + DAY_EXPORT_TOLERANCE)

    measurements: list[Measurement] = []
    dropped_house_consumption_times: list[datetime] = []
    suppressed_rows = 0
    clamped = 0
    for timestamp, imports, exports, generation, ev, row in parsed_rows:
        values = [
            ("grid_import", "total", imports),
            ("grid_export", "total", exports),
            ("ev_charge", "total", ev),
        ]
        values.extend(
            ("grid_import", str(phase), _energy(row, f"pect{phase}")) for phase in range(1, 4)
        )
        values.extend(
            ("grid_export", str(phase), _energy(row, f"nect{phase}")) for phase in range(1, 4)
        )

        if unreliable:
            suppressed_rows += 1
        else:
            values.append(("generation", "total", generation))
            consumption = imports + generation - exports
            if consumption < 0:
                if -consumption <= ROW_NEGATIVE_TOLERANCE * max(imports, exports):
                    consumption = 0.0
                    clamped += 1
                else:
                    dropped_house_consumption_times.append(timestamp)
                    consumption = None
            if consumption is not None:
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
    return HistoryParseResult(
        measurements,
        tuple(dropped_house_consumption_times),
        generation_unreliable=unreliable,
        suppressed_rows=suppressed_rows,
        clamped_house_consumption_rows=clamped,
    )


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
