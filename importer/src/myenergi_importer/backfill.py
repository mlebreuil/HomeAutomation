"""Resumable initial import of Zappi cloud history."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx

from .client import MyenergiClient, MyenergiError, RateLimitError, TransientError
from .history import HistoryError, HistoryUnavailable, parse_history
from .influx import Writer


@dataclass(frozen=True)
class BackfillResult:
    outcome: str
    points_written: int
    next_date: date
    retry_after: int | None = None
    dropped_house_consumption: int = 0
    suppressed_generation_days: int = 0


def run_backfill(
    client: MyenergiClient,
    writer: Writer,
    *,
    start_date: date,
    end_date: date,
    progress_file: Path,
) -> BackfillResult:
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")

    next_date = _load_next_date(progress_file, start_date)
    if next_date > end_date:
        return BackfillResult("complete", 0, next_date)

    run_id = str(uuid4())
    points_written = 0
    dropped_house_consumption = 0
    suppressed_generation_days = 0
    day = next_date

    try:
        zappi_serial = _zappi_serial(client.get_json("/cgi-jstatus-*"))
    except RateLimitError as exc:
        _save_progress(progress_file, start_date, day)
        _record_run(writer, run_id, "partial", start_date, end_date, points_written)
        return BackfillResult(
            "partial",
            points_written,
            day,
            exc.retry_after,
            dropped_house_consumption=dropped_house_consumption,
        )
    except TransientError:
            _save_progress(progress_file, start_date, day)
            _record_run(writer, run_id, "partial", start_date, end_date, points_written)
            return BackfillResult(
                "partial",
                points_written,
                day,
                dropped_house_consumption=dropped_house_consumption,
                suppressed_generation_days=suppressed_generation_days,
            )
    except (MyenergiError, httpx.HTTPError, HistoryError):
        _record_run(writer, run_id, "failed", start_date, end_date, points_written)
        raise

    while day <= end_date:
        try:
            payload = client.get_json(f"/cgi-jday-Z{zappi_serial}-{day.isoformat()}")
        except RateLimitError as exc:
            _save_progress(progress_file, start_date, day)
            _record_run(writer, run_id, "partial", start_date, end_date, points_written)
            return BackfillResult("partial", points_written, day, exc.retry_after)
        except TransientError:
            _save_progress(progress_file, start_date, day)
            _record_run(writer, run_id, "partial", start_date, end_date, points_written)
            return BackfillResult(
                "partial",
                points_written,
                day,
                dropped_house_consumption=dropped_house_consumption,
                suppressed_generation_days=suppressed_generation_days,
            )
        except (MyenergiError, httpx.HTTPError):
            _record_run(writer, run_id, "failed", start_date, end_date, points_written)
            raise

        dropped_times: tuple[datetime, ...] = ()
        suppressed_rows = 0
        try:
            parsed = parse_history(payload, resolution="minute")
            measurements = parsed.measurements
            dropped_times = parsed.dropped_house_consumption_times
            suppressed_rows = parsed.suppressed_rows
            if parsed.generation_unreliable:
                suppressed_generation_days += 1
        except HistoryUnavailable:
            measurements = []
        except HistoryError:
            _record_run(writer, run_id, "failed", start_date, end_date, points_written)
            raise

        # The response carries the next day's first minute; that day writes it itself, with
        # its own plausibility decision.
        measurements = [m for m in measurements if m.time.date() == day]
        points_written += writer.write_measurements(measurements)
        day_dropped = sum(timestamp.date() == day for timestamp in dropped_times)
        writer.record_dropped(day_dropped, "history")
        writer.record_dropped(suppressed_rows, "history_generation")
        dropped_house_consumption += day_dropped
        day += timedelta(days=1)
        _save_progress(progress_file, start_date, day)

    _record_run(writer, run_id, "complete", start_date, end_date, points_written)
    return BackfillResult(
        "complete",
        points_written,
        day,
        dropped_house_consumption=dropped_house_consumption,
        suppressed_generation_days=suppressed_generation_days,
    )


def _zappi_serial(payload: object) -> str:
    if not isinstance(payload, list):
        raise HistoryError("hub status response is not a device list")

    serials: set[str] = set()
    for group in payload:
        if not isinstance(group, dict):
            continue
        devices = group.get("zappi", []) or []
        if not isinstance(devices, list):
            raise HistoryError("hub status contains an invalid Zappi list")
        for device in devices:
            if not isinstance(device, dict):
                continue
            value = device.get("sno")
            if isinstance(value, bool) or not isinstance(value, (str, int)):
                continue
            serial = str(value)
            if serial.isdecimal():
                serials.add(serial)

    if len(serials) != 1:
        raise HistoryError(f"expected exactly one Zappi in hub status; found {len(serials)}")
    return serials.pop()


def _record_run(
    writer: Writer,
    run_id: str,
    outcome: str,
    start_date: date,
    end_date: date,
    points_written: int,
) -> None:
    writer.record_backfill_run(
        run_id=run_id,
        kind="initial",
        outcome=outcome,
        range_start=start_date,
        range_end=end_date,
        points_written=points_written,
        earliest_available=start_date,
    )


def _load_next_date(progress_file: Path, start_date: date) -> date:
    if not progress_file.exists():
        return start_date
    try:
        state = json.loads(progress_file.read_text())
        saved_start = date.fromisoformat(state["start_date"])
        next_date = date.fromisoformat(state["next_date"])
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid backfill progress file: {progress_file}") from exc
    if saved_start != start_date:
        raise ValueError("backfill start date differs from saved progress")
    if next_date < start_date:
        raise ValueError("saved backfill progress precedes the start date")
    return next_date


def _save_progress(progress_file: Path, start_date: date, next_date: date) -> None:
    progress_file.parent.mkdir(parents=True, exist_ok=True)
    temporary = progress_file.with_suffix(progress_file.suffix + ".tmp")
    temporary.write_text(
        json.dumps({"start_date": start_date.isoformat(), "next_date": next_date.isoformat()})
    )
    temporary.replace(progress_file)
