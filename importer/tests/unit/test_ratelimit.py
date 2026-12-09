import json
from datetime import date
from pathlib import Path

import pytest

from myenergi_importer.backfill import run_backfill
from myenergi_importer.client import RateLimitError, TransientError
from myenergi_importer.history import HistoryError


class FakeClient:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.paths = []

    def get_json(self, path):
        self.paths.append(path)
        result = next(self.responses)
        if isinstance(result, Exception):
            raise result
        return result


class FakeWriter:
    def __init__(self):
        self.measurements = []
        self.runs = []
        self.dropped = []

    def write_measurements(self, measurements):
        self.measurements.extend(measurements)
        return len(measurements)

    def record_backfill_run(self, **run):
        self.runs.append(run)

    def record_dropped(self, count, source):
        if count:
            self.dropped.append({"count": count, "source": source})


def test_rate_limit_saves_progress_and_resumes_next_run(tmp_path: Path):
    start = date(2026, 1, 1)
    end = date(2026, 1, 2)
    progress_file = tmp_path / "state" / "progress.json"
    first_client = FakeClient(
        [
            [{"zappi": [{"sno": 87654321}]}],
            [{"yr": 2026, "mon": 1, "dom": 1, "imp": 3600}],
            RateLimitError("rate limited", retry_after=30),
        ]
    )
    writer = FakeWriter()

    first = run_backfill(
        first_client,
        writer,
        start_date=start,
        end_date=end,
        progress_file=progress_file,
    )

    assert first.outcome == "partial"
    assert first.points_written == 11
    assert first.next_date == end
    assert json.loads(progress_file.read_text()) == {
        "start_date": "2026-01-01",
        "next_date": "2026-01-02",
    }
    assert "ANONYMIZED" not in progress_file.read_text()
    assert first_client.paths == [
        "/cgi-jstatus-*",
        "/cgi-jday-Z87654321-2026-01-01",
        "/cgi-jday-Z87654321-2026-01-02",
    ]
    assert writer.runs[-1]["outcome"] == "partial"

    second_client = FakeClient(
        [
            [{"zappi": [{"sno": 87654321}]}],
            {"status": "-14", "statustext": ""},
        ]
    )
    second = run_backfill(
        second_client,
        writer,
        start_date=start,
        end_date=end,
        progress_file=progress_file,
    )

    assert second.outcome == "complete"
    assert second.points_written == 0
    assert second.next_date == date(2026, 1, 3)
    assert second_client.paths == [
        "/cgi-jstatus-*",
        "/cgi-jday-Z87654321-2026-01-02",
    ]
    assert writer.runs[-1]["outcome"] == "complete"


def test_backfill_requires_exactly_one_zappi(tmp_path: Path):
    client = FakeClient([[{"zappi": [{"sno": 87654321}, {"sno": 87654322}]}]])
    writer = FakeWriter()

    with pytest.raises(HistoryError, match="exactly one Zappi"):
        run_backfill(
            client,
            writer,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1),
            progress_file=tmp_path / "progress.json",
        )

    assert client.paths == ["/cgi-jstatus-*"]
    assert writer.runs[-1]["outcome"] == "failed"


def test_backfill_continues_when_derived_consumption_is_negative(tmp_path: Path):
    client = FakeClient(
        [
            [{"zappi": [{"sno": 87654321}]}],
            {"U87654321": [{"yr": 2026, "mon": 1, "dom": 1, "imp": 100, "exp": 200}]},
        ]
    )
    writer = FakeWriter()

    result = run_backfill(
        client,
        writer,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 1),
        progress_file=tmp_path / "progress.json",
    )

    assert result.outcome == "complete"
    assert result.points_written == 10
    assert result.dropped_house_consumption == 1
    assert not any(m.quantity == "house_consumption" for m in writer.measurements)
    assert writer.dropped == [{"count": 1, "source": "history"}]


def test_progress_rejects_a_different_start_date(tmp_path: Path):
    progress_file = tmp_path / "progress.json"
    progress_file.write_text('{"start_date":"2026-01-01","next_date":"2026-01-02"}')

    with pytest.raises(ValueError, match="differs"):
        run_backfill(
            FakeClient([]),
            FakeWriter(),
            start_date=date(2025, 12, 31),
            end_date=date(2026, 1, 2),
            progress_file=progress_file,
        )


def _implausible_day_payload(day_rows: int = 100):
    """Rows that export 20 kJ/min with 1 kJ/min import and no `gep`: the 2021-02-13 pattern."""
    return {
        "U87654321": [
            {
                "yr": 2026,
                "mon": 1,
                "dom": 1,
                "hr": i // 60,
                "min": i % 60,
                "imp": 1000,
                "exp": 20000,
            }
            for i in range(day_rows)
        ]
    }


def test_backfill_counts_days_with_implausible_generation(tmp_path: Path):
    client = FakeClient(
        [
            [{"zappi": [{"sno": 87654321}]}],
            _implausible_day_payload(100),
        ]
    )
    writer = FakeWriter()

    result = run_backfill(
        client,
        writer,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 1),
        progress_file=tmp_path / "progress.json",
    )

    assert result.outcome == "complete"
    assert result.suppressed_generation_days == 1
    assert result.dropped_house_consumption == 0

    quantities = {m.quantity for m in writer.measurements}
    assert "generation" not in quantities
    assert "house_consumption" not in quantities
    assert {"grid_import", "grid_export", "ev_charge"} <= quantities
    # 9 measurements per row: 3 totals (import, export, EV) + 3 pect + 3 nect phases.
    assert result.points_written == 900

    assert {"count": 100, "source": "history_generation"} in writer.dropped


def test_backfill_does_not_flag_plausible_days(tmp_path: Path):
    rows = [
        {
            "yr": 2026,
            "mon": 1,
            "dom": 1,
            "hr": i // 60,
            "min": i % 60,
            "imp": 1000,
            "gep": 3000,
            "exp": 2000,
        }
        for i in range(100)
    ]
    client = FakeClient([[{"zappi": [{"sno": 87654321}]}], {"U87654321": rows}])
    writer = FakeWriter()

    result = run_backfill(
        client,
        writer,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 1),
        progress_file=tmp_path / "progress.json",
    )

    assert result.suppressed_generation_days == 0
    assert {"generation", "house_consumption"} <= {m.quantity for m in writer.measurements}


def test_transient_error_saves_progress_and_returns_partial(tmp_path: Path):
    progress_file = tmp_path / "progress.json"
    client = FakeClient(
        [
            [{"zappi": [{"sno": 87654321}]}],
            [{"yr": 2026, "mon": 1, "dom": 1, "imp": 3600}],
            TransientError("network error"),
        ]
    )
    writer = FakeWriter()

    result = run_backfill(
        client,
        writer,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 2),
        progress_file=progress_file,
    )

    assert result.outcome == "partial"
    assert result.retry_after is None
    assert result.next_date == date(2026, 1, 2)
    assert json.loads(progress_file.read_text())["next_date"] == "2026-01-02"
    assert writer.runs[-1]["outcome"] == "partial"
