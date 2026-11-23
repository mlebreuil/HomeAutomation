"""Read-only discovery of what the myenergi cloud provides (user story 1).

Writes raw (un-anonymised) samples to a directory OUTSIDE the repository and anonymised
excerpts to docs/discovery/samples/. Only GET requests are sent.
"""

from __future__ import annotations

import itertools
import json
import random
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .anonymise import Anonymiser
from .client import AuthError, MyenergiClient, MyenergiError, RateLimitError

DEVICE_PREFIX = {"zappi": "Z", "harvi": "H"}
HISTORY_AGES_DAYS = [1, 7, 30, 90, 365, 730, 1095, 1825]
EXCERPT_ROWS = 5


def _prefix_for(device_type: str, serial: Any) -> str:
    return f"{DEVICE_PREFIX[device_type]}{serial}"


def _day_path(kind: str, device: str, day: date) -> str:
    return f"/cgi-{kind}-{device}-{day.isoformat()}"


def _rows(payload: Any) -> list[dict[str, Any]]:
    """History responses are {"U<serial>": [rows]}; return the rows."""
    if isinstance(payload, dict):
        for value in payload.values():
            if isinstance(value, list):
                return [r for r in value if isinstance(r, dict)]
    return []


def _probe(client: MyenergiClient, path: str) -> dict[str, Any]:
    """GET `path`; return status and payload without raising on expected API errors."""
    started = time.monotonic()
    try:
        payload = client.get_json(path)
        return {"status": 200, "payload": payload, "seconds": time.monotonic() - started}
    except AuthError:
        return {"status": "refused", "payload": None}
    except RateLimitError as exc:
        return {"status": 429, "payload": None, "retry_after": exc.retry_after}
    except MyenergiError as exc:
        return {"status": str(exc), "payload": None}


def _describe_history(payload: Any) -> dict[str, Any]:
    rows = _rows(payload)
    fields = sorted({key for row in rows for key in row})
    return {"rows": len(rows), "fields": fields}


def run_discovery(
    client: MyenergiClient,
    *,
    hub_serial: str,
    api_key: str,
    raw_dir: Path,
    samples_dir: Path,
    refresh_samples: int = 4,
    refresh_interval: float = 10.0,
    rate_probe: int = 0,
    today: date | None = None,
    wrong_key_client: MyenergiClient | None = None,
) -> dict[str, Any]:
    today = today or date.today()
    raw_dir.mkdir(parents=True, exist_ok=True)
    samples_dir.mkdir(parents=True, exist_ok=True)
    anonymiser = Anonymiser(
        secrets=[hub_serial, api_key],
        shift=timedelta(days=random.randint(30, 400), minutes=random.randint(1, 59)),
    )
    summary: dict[str, Any] = {"devices": {}, "requests_made": 0, "rate_limit_seen": False}

    def save(name: str, payload: Any, *, excerpt: bool = True) -> None:
        (raw_dir / f"{name}.json").write_text(json.dumps(payload, indent=2))
        shown = payload
        if excerpt:
            shown = _truncate(payload)
        (samples_dir / f"{name}.json").write_text(json.dumps(anonymiser.anonymise(shown), indent=2))

    # 1. Hub status: which devices exist, and their live fields.
    status = _probe(client, "/cgi-jstatus-*")
    summary["requests_made"] += 1
    if status["payload"] is None:
        summary["status_error"] = status["status"]
        return summary
    save("status-all", status["payload"])
    devices = _devices(status["payload"])

    for device_type, serial in devices:
        entry: dict[str, Any] = {"type": device_type}
        summary["devices"][f"{device_type}-{serial}"] = entry
        code = _prefix_for(device_type, serial)

        # 2. Per-device live status and refresh behaviour.
        live = _probe(client, f"/cgi-jstatus-{DEVICE_PREFIX[device_type]}{serial}")
        summary["requests_made"] += 1
        if live["payload"] is not None:
            save(f"status-{device_type}", live["payload"])
            entry["live_fields"] = sorted(_flatten_keys(live["payload"]))
        entry["refresh"] = _observe_refresh(
            client, code, refresh_samples, refresh_interval, summary
        )

        # 3. History: resolutions per age and earliest available date.
        history: dict[str, Any] = {}
        entry["history"] = history
        for kind, label in (("jday", "minute"), ("jdayhour", "hour")):
            per_age: dict[str, Any] = {}
            history[label] = per_age
            for age in HISTORY_AGES_DAYS:
                day = today - timedelta(days=age)
                result = _probe(client, _day_path(kind, code, day))
                summary["requests_made"] += 1
                info = {"status": result["status"]}
                if result["payload"] is not None:
                    info.update(_describe_history(result["payload"]))
                    if age in (1, 365):
                        save(f"history-{device_type}-{label}-{age}d", result["payload"])
                if result["status"] == 429:
                    summary["rate_limit_seen"] = True
                    info["retry_after"] = result.get("retry_after")
                per_age[f"{age}d"] = info
        entry["earliest"] = _find_earliest(client, code, today, summary)

    # 4. How an invalid key presents (read-only GET with a wrong key).
    if wrong_key_client is not None:
        wrong = _probe(wrong_key_client, "/cgi-jstatus-*")
        summary["requests_made"] += 1
        summary["invalid_key_response"] = wrong["status"]

    # 5. Optional gentle rate probe: N requests at 1 per second.
    if rate_probe:
        summary["rate_probe"] = _rate_probe(client, rate_probe)
        summary["requests_made"] += rate_probe

    (raw_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    (samples_dir / "summary.json").write_text(
        json.dumps(anonymiser.anonymise(summary), indent=2, default=str)
    )
    return summary


def _devices(payload: Any) -> list[tuple[str, Any]]:
    found: list[tuple[str, Any]] = []
    if isinstance(payload, list):
        for group in payload:
            if isinstance(group, dict):
                for device_type in DEVICE_PREFIX:
                    for item in group.get(device_type, []) or []:
                        if isinstance(item, dict) and "sno" in item:
                            found.append((device_type, item["sno"]))
    return found


def _flatten_keys(node: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            keys.add(str(key))
            keys |= _flatten_keys(value)
    elif isinstance(node, list):
        for item in node:
            keys |= _flatten_keys(item)
    return keys


def _truncate(payload: Any) -> Any:
    """Keep only the first few rows of long lists so excerpts stay small."""
    if isinstance(payload, dict):
        return {key: _truncate(value) for key, value in payload.items()}
    if isinstance(payload, list):
        return [_truncate(item) for item in payload[:EXCERPT_ROWS]]
    return payload


def _observe_refresh(
    client: MyenergiClient, code: str, samples: int, interval: float, summary: dict[str, Any]
) -> dict[str, Any]:
    path = f"/cgi-jstatus-{code[0]}{code[1:]}"
    seen: list[str] = []
    for index in range(samples):
        result = _probe(client, path)
        summary["requests_made"] += 1
        seen.append(json.dumps(result["payload"], sort_keys=True))
        if index < samples - 1:
            time.sleep(interval)
    changes = sum(1 for a, b in itertools.pairwise(seen) if a != b)
    return {"samples": samples, "interval_seconds": interval, "changes_observed": changes}


def _find_earliest(
    client: MyenergiClient, code: str, today: date, summary: dict[str, Any]
) -> dict[str, Any]:
    """Bisect between the oldest probed age that has data and the nearest older one without."""

    def has_data(age: int) -> bool:
        result = _probe(client, _day_path("jday", code, today - timedelta(days=age)))
        summary["requests_made"] += 1
        return bool(_rows(result["payload"]))

    newest_missing = None
    oldest_present = None
    for age in HISTORY_AGES_DAYS:
        if has_data(age):
            oldest_present = age
        else:
            newest_missing = age
            break
    if oldest_present is None:
        return {"found": False}
    if newest_missing is None:
        return {"found": True, "age_days_at_least": oldest_present, "bounded": False}
    low, high = oldest_present, newest_missing  # data at `low`, none at `high`
    while high - low > 1:
        mid = (low + high) // 2
        if has_data(mid):
            low = mid
        else:
            high = mid
    earliest = today - timedelta(days=low)
    return {"found": True, "age_days": low, "month": earliest.strftime("%Y-%m")}


def _rate_probe(client: MyenergiClient, count: int) -> dict[str, Any]:
    statuses: list[Any] = []
    started = datetime.now()
    for _ in range(count):
        statuses.append(_probe(client, "/cgi-jstatus-*")["status"])
        time.sleep(1.0)
    return {
        "requests": count,
        "per_second": 1.0,
        "elapsed_seconds": (datetime.now() - started).total_seconds(),
        "statuses": statuses,
        "rate_limited": 429 in statuses,
    }
