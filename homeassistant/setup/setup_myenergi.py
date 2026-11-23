#!/usr/bin/env python3
"""Create the `myenergi` config entry and apply the entity policy (Principle III).

Prerequisites: Home Assistant is running, the owner account exists, and a long-lived access
token is in HOMEASSISTANT_API_TOKEN (see docs/setup-homeassistant.md). Credentials are read
from the environment and never printed. Safe to rerun: an existing entry is kept.

  set -a; . compose/.env; set +a; python homeassistant/setup/setup_myenergi.py
"""

from __future__ import annotations

import httpx
from _common import (
    HomeAssistantSocket,
    base_url,
    entities_to_disable,
    eprint,
    load_policy,
    require_env,
)


def main() -> int:
    policy = load_policy()
    token = require_env("HOMEASSISTANT_API_TOKEN")
    serial = require_env("MYENERGI_HUB_SERIAL")
    api_key = require_env("MYENERGI_API_KEY")
    url = base_url()
    headers = {"Authorization": f"Bearer {token}"}

    socket = HomeAssistantSocket(url, token)
    try:
        entries = socket.call({"type": "config_entries/get", "domain": policy["platform"]})
        if entries:
            entry_id = entries[0]["entry_id"]
            print("myenergi config entry already exists; keeping it")
        else:
            with httpx.Client(base_url=url, headers=headers, timeout=60) as http:
                flow = http.post(
                    "/api/config/config_entries/flow", json={"handler": policy["platform"]}
                ).json()
                result = http.post(
                    f"/api/config/config_entries/flow/{flow['flow_id']}",
                    json={
                        "username": serial,
                        "password": api_key,
                        "app_email": "",
                        "app_password": "",
                    },
                ).json()
            if result.get("type") != "create_entry":
                eprint(f"config flow did not create an entry: {result.get('errors') or 'unknown'}")
                return 1
            entry_id = result["result"]["entry_id"]
            print("myenergi config entry created")

        with httpx.Client(base_url=url, headers=headers, timeout=60) as http:
            flow = http.post(
                "/api/config/config_entries/options/flow", json={"handler": entry_id}
            ).json()
            result = http.post(
                f"/api/config/config_entries/options/flow/{flow['flow_id']}",
                json={
                    "scan_interval": policy["polling_interval_seconds"],
                    "app_email": "",
                    "app_password": "",
                },
            ).json()
        if result.get("type") != "create_entry":
            eprint(f"options flow failed: {result.get('errors') or 'unknown'}")
            return 1
        print(f"polling interval set to {policy['polling_interval_seconds']} s")

        registry = socket.call({"type": "config/entity_registry/list"})
        disabled = entities_to_disable(registry, policy)
        for entity_id in disabled:
            socket.call(
                {
                    "type": "config/entity_registry/update",
                    "entity_id": entity_id,
                    "disabled_by": "user",
                }
            )
        print(f"control entities disabled: {len(disabled)}")
    finally:
        socket.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
