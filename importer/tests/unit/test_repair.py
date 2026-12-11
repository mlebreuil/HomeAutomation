from datetime import UTC, datetime, timedelta

from myenergi_importer.influx import Gap
from myenergi_importer.repair import gap_is_covered


def _minutes(start: datetime, count: int) -> set[datetime]:
    return {start + timedelta(minutes=i) for i in range(count)}


def test_gap_covered_only_when_every_minute_present() -> None:
    start = datetime(2026, 6, 10, 10, 0, tzinfo=UTC)
    gap = Gap("all", "connection", start, start + timedelta(minutes=8))
    assert gap_is_covered(gap, _minutes(start, 8))
    assert not gap_is_covered(gap, _minutes(start, 7))  # last minute missing
    present = _minutes(start, 8) - {start + timedelta(minutes=3)}
    assert not gap_is_covered(gap, present)  # hole in the middle
