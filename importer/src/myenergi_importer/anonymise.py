"""Anonymise myenergi API samples before they are kept in the repository (FR-002).

Removes serial numbers and identifiers, credential strings, and shifts timestamps by a fixed
offset. Measured values are left untouched, because they are the point of the samples.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

SERIAL_KEYS = {"sno", "hsno", "serial", "hub", "hubsno"}
CREDENTIAL_KEYS = {"authorization", "api_key", "apikey", "password", "token", "secret", "key"}
CREDENTIAL_TEXT = re.compile(r"\bDigest\b|\bBasic\b|\bBearer\b", re.IGNORECASE)
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class Anonymiser:
    def __init__(self, secrets: list[str], shift: timedelta) -> None:
        self._secrets = [s for s in secrets if s]
        self._shift = shift
        self._placeholders: dict[str, str] = {}

    # -- public -----------------------------------------------------------------------------
    def anonymise(self, data: Any) -> Any:
        for serial in _collect_serials(data):
            self._placeholder(serial)
        return self._walk(data)

    # -- internals --------------------------------------------------------------------------
    def _placeholder(self, value: Any) -> str:
        text = str(value)
        if text not in self._placeholders:
            self._placeholders[text] = f"SERIAL-{len(self._placeholders) + 1}"
        return self._placeholders[text]

    def _scrub_text(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, "REDACTED")
        for original, placeholder in self._placeholders.items():
            text = text.replace(original, placeholder)
        if CREDENTIAL_TEXT.search(text):
            return "REDACTED"
        return text

    def _walk(self, node: Any) -> Any:
        if isinstance(node, dict):
            node = self._shift_timestamps(node)
            out: dict[str, Any] = {}
            for key, value in node.items():
                new_key = self._scrub_text(str(key))
                lowered = str(key).lower()
                if lowered in CREDENTIAL_KEYS:
                    out[new_key] = "REDACTED"
                elif lowered in SERIAL_KEYS:
                    out[new_key] = self._placeholder(value)
                else:
                    out[new_key] = self._walk(value)
            return out
        if isinstance(node, list):
            return [self._walk(item) for item in node]
        if isinstance(node, str):
            return self._scrub_text(node)
        return node

    def _shift_timestamps(self, node: dict[str, Any]) -> dict[str, Any]:
        node = dict(node)
        if {"yr", "mon", "dom"} <= node.keys():
            moment = datetime(
                int(node["yr"]), int(node["mon"]), int(node["dom"]),
                int(node.get("hr", 0)), int(node.get("min", 0)),
            ) + self._shift  # fmt: skip
            node.update(yr=moment.year, mon=moment.month, dom=moment.day)
            if "hr" in node:
                node["hr"] = moment.hour
            if "min" in node:
                node["min"] = moment.minute
            if "dow" in node:
                node["dow"] = DOW[moment.weekday()]
        if "dat" in node and "tim" in node:
            try:
                moment = datetime.strptime(f"{node['dat']} {node['tim']}", "%d-%m-%Y %H:%M:%S")
            except ValueError:
                return node
            moment += self._shift
            node["dat"] = moment.strftime("%d-%m-%Y")
            node["tim"] = moment.strftime("%H:%M:%S")
        return node


def _collect_serials(node: Any) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if str(key).lower() in SERIAL_KEYS and not isinstance(value, (dict, list)):
                found.append(str(value))
            else:
                found.extend(_collect_serials(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_collect_serials(item))
    return found
