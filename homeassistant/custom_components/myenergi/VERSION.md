# Vendored ha-myenergi

- **Version**: 0.2.0 (latest stable release; 0.2.1 was a prerelease at the time)
- **Source**: https://github.com/CJNE/ha-myenergi/releases/tag/0.2.0
- **Vendored on**: 2026-11-23
- **Tarball SHA-256**: 5b189248ab880380fa70852c5924075358e1320cf5fae79f08138d57b523121f
- **Runtime dependency**: `pymyenergi==0.2.3` (installed by Home Assistant from PyPI at start, so the
  Home Assistant container needs internet access on first start)
- **Defaults relied on**: scan interval 60 s (`SCAN_INTERVAL` in `__init__.py`, adjustable 1 to 300 s
  through the options flow)
- **Local changes**: none. Review updates quarterly (docs/inventory.md); never edit these files in place.
- **Control surface**: the `number`, `select` and `switch` platforms and the services in
  `services.yaml` can change device settings. The platforms are disabled by
  `homeassistant/setup/entity-policy.yaml`; the services cannot be disabled and MUST NOT be called
  (FR-017).
