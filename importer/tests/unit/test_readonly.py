"""FR-017: the myenergi client must never send anything but GET requests."""

import httpx
import pytest
import respx

from myenergi_importer.client import AuthError, MyenergiClient, RateLimitError, TransientError

DIRECTOR = "https://director.myenergi.net"
ASN = "https://s18.myenergi.net"


@pytest.fixture
def client():
    with MyenergiClient("12345678", "not-a-real-key") as c:
        yield c


def test_client_exposes_no_write_methods(client):
    for name in ("post", "put", "patch", "delete", "request", "send"):
        assert not hasattr(client, name)


@respx.mock
def test_only_get_requests_are_sent(client):
    respx.get(f"{DIRECTOR}/cgi-jstatus-*").mock(
        return_value=httpx.Response(401, headers={"X_MYENERGI-asn": "s18.myenergi.net"})
    )
    respx.get(f"{ASN}/cgi-jstatus-*").mock(return_value=httpx.Response(200, json=[{"zappi": []}]))
    respx.get(f"{ASN}/cgi-jdayhour-Z1-2025-01-01").mock(return_value=httpx.Response(200, json={}))

    client.get_json("/cgi-jstatus-*")
    client.get_json("/cgi-jdayhour-Z1-2025-01-01")

    assert respx.calls.call_count >= 2
    assert {call.request.method for call in respx.calls} == {"GET"}


@respx.mock
def test_refused_access_raises_auth_error(client):
    respx.get(url__regex=r"https://.*myenergi\.net/.*").mock(return_value=httpx.Response(401))
    with pytest.raises(AuthError):
        client.get_json("/cgi-jstatus-*")
    assert {call.request.method for call in respx.calls} == {"GET"}


@respx.mock
def test_rate_limit_raises_with_retry_after(client):
    respx.get(url__regex=r"https://.*myenergi\.net/.*").mock(
        return_value=httpx.Response(429, headers={"Retry-After": "30"})
    )
    with pytest.raises(RateLimitError) as exc:
        client.get_json("/cgi-jstatus-*")
    assert exc.value.retry_after == 30


@respx.mock
def test_transient_timeout_is_retried_with_get_only():
    route = respx.get(url__regex=r"https://.*myenergi\.net/.*").mock(
        side_effect=[httpx.ReadTimeout("slow"), httpx.Response(200, json=[])]
    )
    with MyenergiClient("12345678", "not-a-real-key", retry_delays=(0, 0)) as c:
        assert c.get_json("/cgi-jstatus-*") == []
    assert route.call_count == 2
    assert {call.request.method for call in respx.calls} == {"GET"}


@respx.mock
def test_persistent_timeout_raises_transient_error():
    respx.get(url__regex=r"https://.*myenergi\.net/.*").mock(
        side_effect=httpx.ReadTimeout("slow")
    )
    with MyenergiClient("12345678", "not-a-real-key", retry_delays=(0, 0)) as c:
        with pytest.raises(TransientError):
            c.get_json("/cgi-jstatus-*")