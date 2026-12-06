import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from myenergi_importer.history import HistoryError, parse_history

FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_parse_sparse_minute_history_and_derive_consumption():
    payload = json.loads((FIXTURES / "history-minute.json").read_text())

    parsed = parse_history(payload)
    measurements = parsed.measurements

    assert len(measurements) == 22
    assert parsed.dropped_house_consumption_times == ()
    first_row = [m for m in measurements if m.time == datetime(2026, 1, 1, tzinfo=UTC)]
    by_key = {(m.quantity, m.phase): m.energy_wh for m in first_row}
    assert by_key[("grid_import", "total")] == pytest.approx(1.0)
    assert by_key[("grid_export", "total")] == pytest.approx(0.5)
    assert by_key[("generation", "total")] == pytest.approx(2.0)
    assert by_key[("ev_charge", "total")] == pytest.approx(1.0)
    assert by_key[("house_consumption", "total")] == pytest.approx(2.5)
    assert by_key[("grid_import", "1")] == pytest.approx(0.5)
    assert by_key[("grid_export", "3")] == pytest.approx(1 / 6)

    sparse_row = [m for m in measurements if m.time == datetime(2026, 1, 1, 1, 2, tzinfo=UTC)]
    sparse_values = {(m.quantity, m.phase): m.energy_wh for m in sparse_row}
    assert sparse_values[("grid_import", "total")] == pytest.approx(1.0)
    assert sparse_values[("grid_export", "total")] == 0
    assert sparse_values[("generation", "total")] == 0
    assert sparse_values[("ev_charge", "total")] == 0
    assert sparse_values[("house_consumption", "total")] == pytest.approx(1.0)
    assert all(m.resolution == "minute" for m in measurements)


def test_parse_hourly_records_with_hour_resolution():
    payload = [{"yr": 2026, "mon": 2, "dom": 3, "hr": 4, "imp": 7200}]

    parsed = parse_history(payload, resolution="hour")

    assert all(m.resolution == "hour" for m in parsed.measurements)
    assert parsed.measurements[0].time == datetime(2026, 2, 3, 4, tzinfo=UTC)
    assert parsed.dropped_house_consumption_times == ()


def test_negative_derived_consumption_is_omitted_and_counted():
    parsed = parse_history(
        [{"yr": 2026, "mon": 2, "dom": 3, "hr": 4, "min": 5, "imp": 100, "exp": 200}]
    )

    assert len(parsed.measurements) == 10
    assert not any(m.quantity == "house_consumption" for m in parsed.measurements)
    assert parsed.dropped_house_consumption_times == (datetime(2026, 2, 3, 4, 5, tzinfo=UTC),)


def test_reject_unavailable_and_invalid_history_responses():
    with pytest.raises(HistoryError, match="unavailable"):
        parse_history({"status": "-14", "statustext": ""})
    with pytest.raises(HistoryError, match="no row list"):
        parse_history({})
    with pytest.raises(HistoryError, match="timestamp"):
        parse_history([{"yr": 2026, "mon": 13, "dom": 1}])
    with pytest.raises(HistoryError, match="not numeric"):
        parse_history([{"yr": 2026, "mon": 1, "dom": 1, "imp": "unknown"}])
    with pytest.raises(HistoryError, match="valid range"):
        parse_history([{"yr": 2026, "mon": 1, "dom": 1, "imp": 10**1000}])
