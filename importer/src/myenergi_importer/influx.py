"""InfluxDB writer (contracts/influxdb-schema.md).

Writes measurements to `energy_raw` and records to `health`. Points are keyed by
(measurement, tags, timestamp), so writing the same Measurement identity again overwrites it:
repeated backfill never creates duplicates (FR-013).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime

from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

from .config import Settings
from .devices import DEVICE_MEASUREMENT, Device
from .models import Measurement

RAW_BUCKET = "energy_raw"
HEALTH_BUCKET = "health"


def to_point(m: Measurement) -> Point:
    point = (
        Point(m.measurement)
        .tag("device", m.device)
        .tag("quantity", m.quantity)
        .tag("phase", m.phase)
        .tag("source", m.source)
        .field("resolution", m.resolution)
        .time(m.time, WritePrecision.S)
    )
    if m.power_w is not None:
        point = point.field("power_w", float(m.power_w))
    else:
        point = point.field("energy_wh", float(m.energy_wh))
    return point


def device_point(device: Device) -> Point:
    point = (
        Point(DEVICE_MEASUREMENT)
        .tag("device", device.device)
        .field("type", device.type)
        .field("phases", device.phases)
        .field("status", device.status)
        .time(datetime.now(UTC), WritePrecision.S)
    )
    if device.last_seen is not None:
        point = point.field("last_seen", int(device.last_seen.timestamp()))
    return point


class Writer:
    def __init__(self, settings: Settings, *, write_api=None, client=None) -> None:
        self._org = settings.influxdb_org
        self._client = client
        if write_api is None:
            self._client = InfluxDBClient(
                url=settings.influxdb_url, token=settings.influxdb_token, org=settings.influxdb_org
            )
            write_api = self._client.write_api(write_options=SYNCHRONOUS)
        self._write = write_api

    def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def write_measurements(self, measurements: Iterable[Measurement]) -> int:
        points = [to_point(m) for m in measurements]
        if points:
            self._write.write(bucket=RAW_BUCKET, org=self._org, record=points)
        return len(points)

    def write_devices(self, devices: Iterable[Device]) -> int:
        points = [device_point(d) for d in devices]
        if points:
            self._write.write(bucket=HEALTH_BUCKET, org=self._org, record=points)
        return len(points)

    def record_backfill_run(
        self,
        *,
        run_id: str,
        kind: str,
        outcome: str,
        range_start: date,
        range_end: date,
        points_written: int,
        earliest_available: date,
    ) -> None:
        point = (
            Point("backfill_run")
            .tag("run_id", run_id)
            .field("kind", kind)
            .field("outcome", outcome)
            .field("range_start", range_start.isoformat())
            .field("range_end", range_end.isoformat())
            .field("points_written", int(points_written))
            .field("earliest_available", earliest_available.isoformat())
            .time(datetime.now(UTC), WritePrecision.S)
        )
        self._write.write(bucket=HEALTH_BUCKET, org=self._org, record=point)

    def record_dropped(self, count: int, source: str) -> None:
        """Invalid values are dropped, never written as zero, and counted in `health`."""
        if count <= 0:
            return
        point = (
            Point("ingest_dropped")
            .tag("source", source)
            .field("count", int(count))
            .time(datetime.now(UTC), WritePrecision.S)
        )
        self._write.write(bucket=HEALTH_BUCKET, org=self._org, record=point)
