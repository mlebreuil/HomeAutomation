DSM version: DSM 7.4.1-90080 Update 2

# Device inventory and automation intent

| Item | Detail |
|---|---|
| NAS | Synology DS725+, DSM 7.4.1, Container Manager (Docker Compose) |
| myenergi hub | one hub; serial and API key only in `compose/.env` (never in the repository) |
| Zappi | EV charger with grid clamps (three phases); live and per-minute cloud history |
| Harvi | solar generation clamps (three phases); live data only, no cloud history |
| Not present | Eddi, Libbi |

**Automation intent**: none. The platform only reads (FR-017): no myenergi setting is changed, and
the control entities of the integration are disabled (`homeassistant/setup/entity-policy.yaml`,
checked by `homeassistant/setup/verify_entity_policy.py`). Collection depends on the myenergi cloud
and is non-essential; storage and dashboards work without it. Any later automation that acts on a
device needs its own feature, with a local fallback (constitution principles I and II).

## Quarterly review (constitution Security; research.md R2)

Once a quarter, record the date and the outcome in `docs/decisions.md`:

1. **`ha-myenergi`**: compare the vendored release (`homeassistant/custom_components/myenergi/VERSION.md`)
   with the latest release and read its change log. Update only after review, then re-run
   `homeassistant/setup/verify_entity_policy.py`.
2. **Image tags**: compare the pinned tags in `compose/VERSIONS.md` with the latest stable ones
   (InfluxDB 2.7 line, Grafana, Home Assistant). Update the tag, the date and `compose/docker-compose.yml`
   together; run `scripts/check.sh`.
3. **Device firmware**: check the Zappi and Harvi firmware in the myenergi app and note any update
   or release note affecting the cloud API; re-run discovery if the API behaviour may have changed.
