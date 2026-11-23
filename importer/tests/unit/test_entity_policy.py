"""The entity policy disables exactly the myenergi control entities (FR-017)."""

import importlib.util
import sys
from pathlib import Path

SETUP = Path(__file__).resolve().parents[3] / "homeassistant" / "setup"
sys.path.insert(0, str(SETUP))
spec = importlib.util.spec_from_file_location("ha_common", SETUP / "_common.py")
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)

REGISTRY = [
    {"entity_id": "sensor.myenergi_zappi_power", "platform": "myenergi", "disabled_by": None},
    {"entity_id": "number.myenergi_zappi_mgl", "platform": "myenergi", "disabled_by": None},
    {"entity_id": "select.myenergi_zappi_mode", "platform": "myenergi", "disabled_by": None},
    {"entity_id": "switch.myenergi_boost", "platform": "myenergi", "disabled_by": "user"},
    {"entity_id": "switch.other_plug", "platform": "tplink", "disabled_by": None},
]


def test_policy_file_is_valid_and_polls_every_60_seconds():
    policy = common.load_policy()
    assert policy["polling_interval_seconds"] == 60
    assert set(policy["disable_domains"]) == {"number", "select", "switch"}


def test_only_enabled_myenergi_control_entities_are_selected():
    policy = common.load_policy()
    assert common.entities_to_disable(REGISTRY, policy) == [
        "number.myenergi_zappi_mgl",
        "select.myenergi_zappi_mode",
    ]
