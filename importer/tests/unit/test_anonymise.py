"""FR-002: samples kept in the repository carry no serials, credentials or exact timestamps."""

import json
from datetime import timedelta

from myenergi_importer.anonymise import Anonymiser

SERIAL = "12345678"
API_KEY = "s3cretApiKeyValue"
ZAPPI_SNO = 87654321


def make():
    return Anonymiser(secrets=[SERIAL, API_KEY], shift=timedelta(days=37, minutes=13))


def test_serials_identifiers_and_credentials_are_removed():
    raw = {
        "zappi": [{"sno": ZAPPI_SNO, "dat": "22-11-2025", "tim": "10:30:00", "ectp1": 1200}],
        "note": f"auth for hub {SERIAL} with key {API_KEY}",
        "url": f"https://s18.myenergi.net/cgi-jstatus-Z{ZAPPI_SNO}",
        "nested": [{"sno": 11112222}],
    }
    text = json.dumps(make().anonymise(raw))
    for forbidden in (SERIAL, API_KEY, str(ZAPPI_SNO), "11112222"):
        assert forbidden not in text


def test_values_are_preserved():
    out = make().anonymise({"zappi": [{"sno": ZAPPI_SNO, "ectp1": 1200, "gen": 3400}]})
    assert out["zappi"][0]["ectp1"] == 1200
    assert out["zappi"][0]["gen"] == 3400


def test_status_timestamps_are_shifted():
    out = make().anonymise({"dat": "22-11-2025", "tim": "10:30:00"})
    assert (out["dat"], out["tim"]) == ("29-12-2025", "10:43:00")


def test_day_record_timestamps_are_shifted_consistently():
    rows = [{"yr": 2025, "mon": 11, "dom": 22, "hr": 23, "min": 50, "imp": 60}]
    out = make().anonymise({"U87654321": rows})
    row = next(iter(out.values()))[0]
    assert (row["yr"], row["mon"], row["dom"], row["hr"], row["min"]) == (2025, 12, 30, 0, 3)
    assert row["imp"] == 60


def test_same_serial_maps_to_same_placeholder():
    a = make().anonymise({"x": {"sno": ZAPPI_SNO}, "y": {"sno": ZAPPI_SNO}})
    assert a["x"]["sno"] == a["y"]["sno"]


def test_credential_looking_strings_are_removed_even_if_not_known():
    out = make().anonymise({"headers": {"Authorization": 'Digest username="x", response="abc"'}})
    assert "Digest" not in json.dumps(out)
