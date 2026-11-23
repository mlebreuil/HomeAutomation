#!/usr/bin/env python3
"""Fail if any control entity listed by the entity policy is enabled (FR-017).

set -a; . compose/.env; set +a; python homeassistant/setup/verify_entity_policy.py
"""

from __future__ import annotations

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
    socket = HomeAssistantSocket(base_url(), require_env("HOMEASSISTANT_API_TOKEN"))
    try:
        registry = socket.call({"type": "config/entity_registry/list"})
    finally:
        socket.close()
    enabled = entities_to_disable(registry, policy)
    if enabled:
        eprint("control entities still enabled:")
        for entity_id in enabled:
            eprint(f"  {entity_id}")
        return 1
    print("entity policy OK: no myenergi control entity is enabled")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
