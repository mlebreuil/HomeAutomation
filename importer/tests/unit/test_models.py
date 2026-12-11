from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from myenergi_importer.config import Settings
from myenergi_importer.devices import from_status
from myenergi_importer.influx import Writer, to_point
from myenergi_importer.models import Measurement, joules_to_wh

T = datetime(2026, 11, 22, 12, 0, tzinfo=UTC)


def cloud(**kw):
    base = {
        "device": "zappi", "quantity": "grid_import", "phase": "total", "source": "cloud",
        "resolution": "minute", "time": T, "energy_wh": 10.0,
    }  # fmt: skip
    return Measurement(**{**base, **kw})


def live(**kw):
    base = {
        "device": "harvi", "quantity": "generation", "phase": "1", "source": "live",
        "resolution": "live", "time": T, "power_w": -12.0,
    }  # fmt: skip
    return Measurement(**{**base, **kw})


def test_joules_per_minute_convert_to_wh():
    assert joules_to_wh(10080) == pytest.approx(2.8)


def test_exactly_one_value_is_required():
    with pytest.raises(ValidationError):
        cloud(energy_wh=None)  # missing is never zero
    with pytest.raises(ValidationError):
        cloud(power_w=1.0)


def test_invalid_values_are_rejected():
    for bad in (float("nan"), float("inf"), -1.0):
        with pytest.raises(ValidationError):
            cloud(energy_wh=bad)
    with pytest.raises(ValidationError):
        cloud(time=datetime(2026, 1, 1))  # naive timestamp


def test_unknown_quantity_phase_and_source_rules():
    with pytest.raises(ValidationError):
        cloud(quantity="battery")
    with pytest.raises(ValidationError):
        cloud(phase="4")
    with pytest.raises(ValidationError):
        cloud(resolution="live")  # cloud data is never 'live'
    with pytest.raises(ValidationError):
        live(resolution="minute")


def test_live_power_may_be_negative():
    assert live(power_w=-54.0).power_w == -54.0


def test_point_keys_same_identity_same_series_and_time():
    a, b = cloud(energy_wh=1.0), cloud(energy_wh=2.0)
    assert a.identity == b.identity
    la, lb = to_point(a).to_line_protocol(), to_point(b).to_line_protocol()
    assert la.split(" ")[0] == lb.split(" ")[0]  # measurement + tags
    assert la.split(" ")[-1] == lb.split(" ")[-1]  # timestamp
    assert la.startswith("myenergi_minute,")
    assert to_point(live()).to_line_protocol().startswith("myenergi_live,")


def test_writer_writes_buckets_and_counts_drops():
    calls = []

    class Fake:
        def write(self, **kw):
            calls.append(kw)

    settings = Settings(hub_serial="x", api_key="y", influxdb_org="home", influxdb_token="t")
    w = Writer(settings, write_api=Fake())
    assert w.write_measurements([cloud(), live()]) == 2
    assert w.write_measurements([]) == 0
    w.record_dropped(0, "history")
    w.record_dropped(3, "history")
    assert [c["bucket"] for c in calls] == ["energy_raw", "health"]
    assert "count=3i" in calls[1]["record"].to_line_protocol()


def test_writer_records_backfill_run_in_health_bucket():
    calls = []

    class Fake:
        def write(self, **kw):
            calls.append(kw)

    settings = Settings(hub_serial="x", api_key="y", influxdb_org="home", influxdb_token="t")
    writer = Writer(settings, write_api=Fake())
    writer.record_backfill_run(
        run_id="run-1",
        kind="initial",
        outcome="complete",
        range_start=date(2026, 1, 1),
        range_end=date(2026, 1, 2),
        points_written=22,
        earliest_available=date(2026, 1, 1),
    )

    assert calls[0]["bucket"] == "health"
    line = calls[0]["record"].to_line_protocol()
    assert line.startswith("backfill_run,run_id=run-1 ")
    assert 'outcome="complete"' in line
    assert "points_written=22i" in line


def test_devices_from_status_are_three_phase_without_serial():
    payload = [
        {"zappi": [{"sno": 1, "dat": "22-11-2026", "tim": "10:30:00", "phaseSetting": "SINGLE_PHASE"}]},
        {"harvi": [{"sno": 2, "dat": "22-11-2026", "tim": "10:29:00"}]},
        {"eddi": []},
    ]  # fmt: skip
    devices = from_status(payload)
    assert {d.device: d.phases for d in devices} == {"zappi": 3, "harvi": 3}
    assert all(d.status == "reporting" for d in devices)
    assert "sno" not in " ".join(d.model_dump_json() for d in devices)
