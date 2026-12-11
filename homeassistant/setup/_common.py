"""Shared helpers for the Home Assistant setup scripts (stdlib + websockets + pyyaml).

Credentials come from the environment only and are never printed.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import yaml

POLICY_PATH = Path(__file__).with_name("entity-policy.yaml")


def load_policy(path: Path = POLICY_PATH) -> dict:
    policy = yaml.safe_load(path.read_text())
    for key in ("platform", "polling_interval_seconds", "disable_domains"):
        if key not in policy:
            raise SystemExit(f"entity policy is missing '{key}'")
    return policy


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"missing required environment variable {name}")
    return value


def base_url() -> str:
    return os.environ.get("HOMEASSISTANT_URL", "http://localhost:8123").rstrip("/")


def entities_to_disable(registry: list[dict], policy: dict) -> list[str]:
    """Entity IDs of the integration's control entities that are still enabled."""
    domains = set(policy["disable_domains"])
    return [
        e["entity_id"]
        for e in registry
        if e.get("platform") == policy["platform"]
        and e["entity_id"].split(".", 1)[0] in domains
        and e.get("disabled_by") is None
    ]


class HomeAssistantSocket:
    """Minimal synchronous Home Assistant WebSocket API client."""

    def __init__(self, url: str, token: str) -> None:
        from websockets.sync.client import connect

        ws_url = url.replace("http", "ws", 1) + "/api/websocket"
        self._ws = connect(ws_url)
        json.loads(self._ws.recv())  # auth_required
        self._ws.send(json.dumps({"type": "auth", "access_token": token}))
        if json.loads(self._ws.recv()).get("type") != "auth_ok":
            raise SystemExit("Home Assistant refused the API token")
        self._next = 1

    def call(self, message: dict) -> object:
        message = {**message, "id": self._next}
        self._next += 1
        self._ws.send(json.dumps(message))
        while True:
            reply = json.loads(self._ws.recv())
            if reply.get("id") == message["id"]:
                if not reply.get("success"):
                    raise SystemExit(f"Home Assistant error for {message['type']}")
                return reply.get("result")

    def close(self) -> None:
        self._ws.close()


def eprint(*args: object) -> None:
    print(*args, file=sys.stderr)
