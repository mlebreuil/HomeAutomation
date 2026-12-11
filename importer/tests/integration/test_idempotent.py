"""Idempotent import against a throwaway InfluxDB (FR-013).

Run with `pytest -m integration`; needs Docker. Writes the same fixture day twice and checks that
the point count does not change.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import pytest

from myenergi_importer.config import Settings
from myenergi_importer.history import parse_history
from myenergi_importer.influx import Writer

pytestmark = pytest.mark.integration

FIXTURE = Path(__file__).parent.parent / "fixtures" / "history-minute.json"
IMAGE = "influxdb:2.7.12"


@pytest.fixture
def influx():
    if shutil.which("docker") is None:
        pytest.skip("docker not available")
    name = f"importer-it-{uuid.uuid4().hex[:8]}"
    subprocess.run(
        ["docker", "run", "-d", "--rm", "--name", name, "-p", "127.0.0.1::8086",
         "-e", "DOCKER_INFLUXDB_INIT_MODE=setup", "-e", "DOCKER_INFLUXDB_INIT_USERNAME=tester",
         "-e", "DOCKER_INFLUXDB_INIT_PASSWORD=password-for-tests",
         "-e", "DOCKER_INFLUXDB_INIT_ORG=test", "-e", "DOCKER_INFLUXDB_INIT_BUCKET=energy_raw",
         "-e", "DOCKER_INFLUXDB_INIT_ADMIN_TOKEN=token", IMAGE],
        check=True, capture_output=True,
    )  # fmt: skip
    try:
        port = subprocess.run(
            ["docker", "port", name, "8086/tcp"], check=True, capture_output=True, text=True
        ).stdout.split(":")[-1].strip()  # fmt: skip
        url = f"http://127.0.0.1:{port}"
        for _ in range(60):
            if (
                subprocess.run(
                    ["curl", "-sf", f"{url}/health"], check=False, capture_output=True
                ).returncode
                == 0
            ):
                break
            time.sleep(1)
        subprocess.run(
            ["docker", "exec", name, "influx", "bucket", "create", "-n", "health", "-o", "test",
             "-t", "token"], check=True, capture_output=True,
        )  # fmt: skip
        yield name, url
    finally:
        subprocess.run(["docker", "rm", "-f", name], check=False, capture_output=True)


COUNT_QUERY = (
    'from(bucket:"energy_raw")|>range(start:2000-01-01T00:00:00Z)'
    '|>filter(fn:(r)=>r._measurement=="myenergi_minute" and r._field=="energy_wh")|>count()'
    "|>group()|>sum()"
)


def _count(name: str) -> int:
    out = subprocess.run(
        ["docker", "exec", "-e", "INFLUX_TOKEN=token", name, "influx", "query", "-o", "test",
         COUNT_QUERY],
        check=True, capture_output=True, text=True,
    ).stdout  # fmt: skip
    return int(out.split()[-1])


def test_import_twice_gives_same_point_count(influx) -> None:
    name, url = influx
    settings = Settings(
        hub_serial="x", api_key="x", influxdb_url=url, influxdb_org="test", influxdb_token="token"
    )
    measurements = parse_history(json.loads(FIXTURE.read_text())).measurements
    assert measurements
    writer = Writer(settings)
    try:
        writer.write_measurements(measurements)
        first = _count(name)
        writer.write_measurements(measurements)
        second = _count(name)
    finally:
        writer.close()
    assert first > 0
    assert second == first
