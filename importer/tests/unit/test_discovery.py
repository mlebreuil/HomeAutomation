"""Discovery writes anonymised excerpts: no serial or key may reach the samples folder."""

from datetime import date

import httpx
import respx

from myenergi_importer.client import MyenergiClient
from myenergi_importer.discovery import run_discovery

SERIAL = "12345678"
API_KEY = "s3cretApiKeyValue"
ZAPPI = 87654321
HOST = "https://director.myenergi.net"


@respx.mock
def test_discovery_samples_contain_no_identifiers(tmp_path):
    status = [{"zappi": [{"sno": ZAPPI, "dat": "22-11-2025", "tim": "10:30:00", "ectp1": 900}]}]
    day = {f"U{ZAPPI}": [{"yr": 2025, "mon": 11, "dom": 21, "hr": 0, "min": 0, "imp": 60}]}
    respx.get(f"{HOST}/cgi-jstatus-*").mock(return_value=httpx.Response(200, json=status))
    respx.get(f"{HOST}/cgi-jstatus-Z{ZAPPI}").mock(return_value=httpx.Response(200, json=status))
    respx.get(url__regex=rf"{HOST}/cgi-jday(hour)?-Z{ZAPPI}-.*").mock(
        return_value=httpx.Response(200, json=day)
    )
    raw, samples = tmp_path / "raw", tmp_path / "samples"

    with MyenergiClient(SERIAL, API_KEY) as client:
        summary = run_discovery(
            client, hub_serial=SERIAL, api_key=API_KEY, raw_dir=raw, samples_dir=samples,
            refresh_samples=2, refresh_interval=0, today=date(2025, 11, 23),
        )  # fmt: skip

    assert "zappi-" + str(ZAPPI) in summary["devices"]
    assert (raw / "status-all.json").exists()
    assert {c.request.method for c in respx.calls} == {"GET"}
    written = "".join(p.read_text() for p in samples.glob("*.json"))
    assert written
    for forbidden in (SERIAL, API_KEY, str(ZAPPI)):
        assert forbidden not in written
