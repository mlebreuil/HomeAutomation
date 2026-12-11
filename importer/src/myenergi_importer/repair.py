"""Daily repair: re-read recent cloud history, fill gaps, mark repaired gaps."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import httpx

from .backfill import _zappi_serial
from .client import MyenergiClient, MyenergiError, RateLimitError, TransientError
from .history import HistoryError, HistoryUnavailable, parse_history
from .influx import Gap, Writer

MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class RepairResult:
    outcome: str
    points_written: int
    gaps_repaired: int
    gaps_left: int


def gap_is_covered(gap: Gap, minutes: set[datetime]) -> bool:
    """True only if cloud minute data exists for every minute of the gap (Collection Gap.state)."""
    moment = gap.start.replace(second=0, microsecond=0)
    while moment < gap.end:
        if moment not in minutes:
            return False
        moment += MINUTE
    return True


def run_repair(
    client: MyenergiClient,
    writer: Writer,
    *,
    days: int = 7,
    today: date | None = None,
) -> RepairResult:
    if days < 1:
        raise ValueError("days must be at least 1")
    today = today or datetime.now(UTC).date()
    first = today - timedelta(days=days - 1)
    run_id = str(uuid4())
    points = 0
    minutes: set[datetime] = set()
    outcome = "complete"

    def record(result: str) -> None:
        writer.record_backfill_run(
            run_id=run_id,
            kind="daily_repair",
            outcome=result,
            range_start=first,
            range_end=today,
            points_written=points,
            earliest_available=first,
        )

    try:
        serial = _zappi_serial(client.get_json("/cgi-jstatus-*"))
        day = first
        while day <= today:
            try:
                payload = client.get_json(f"/cgi-jday-Z{serial}-{day.isoformat()}")
                parsed = parse_history(payload, resolution="minute")
            except HistoryUnavailable:
                day += timedelta(days=1)
                continue
            rows = [m for m in parsed.measurements if m.time.date() == day]
            points += writer.write_measurements(rows)
            minutes.update(m.time for m in rows)
            writer.record_dropped(parsed.suppressed_rows, "history_generation")
            day += timedelta(days=1)
    except (RateLimitError, TransientError):
        outcome = "partial"
    except (MyenergiError, httpx.HTTPError, HistoryError):
        record("failed")
        raise

    repaired = left = 0
    since = datetime(first.year, first.month, first.day, tzinfo=UTC)
    for gap in writer.closed_gaps(since):
        if gap_is_covered(gap, minutes):
            writer.mark_repaired(gap)
            repaired += 1
        else:
            left += 1
    record(outcome)
    return RepairResult(outcome, points, repaired, left)
