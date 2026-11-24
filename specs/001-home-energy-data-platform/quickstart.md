# Quickstart: validating the platform

Prerequisites: Synology DS725+ with Container Manager, the myenergi hub serial and API key,
a shared folder for volumes included in the Synology backup. For deployment and testing over SSH
(account, key, firewall, Docker access, git deploy key), see
[docs/nas-prerequisites.md](../../docs/nas-prerequisites.md).

## 1. Discovery (story 1)
1. Copy `compose/.env.example` to `compose/.env` and fill in the hub serial and API key.
2. Run the discovery command of the importer (one-shot container).
3. Expect `docs/discovery/findings.md` and anonymised samples; check against
   [contracts/discovery-findings-template.md](contracts/discovery-findings-template.md).

## 2. Start the stack
1. `docker compose -f compose/docker-compose.yml config` must succeed.
2. `docker compose -f compose/docker-compose.yml up -d`.
3. Create the Home Assistant owner account and a long-lived access token (profile page, Security tab), and put the token in `compose/.env` as the Home Assistant API token. Then run the setup script (`homeassistant/setup/setup_myenergi.py`) to add the `myenergi` integration and apply the entity policy.
4. Expect Zappi and Harvi entities, and points arriving in `energy_raw`.

## 3. Verify success criteria
- **SC-002**: next day, the Grafana "Live & daily" dashboard shows both devices.
- **SC-003**: after a week, the "Health & gaps" dashboard shows every gap with a cause.
- **SC-004**: open the monthly dashboard; read the solar-powered share of EV charging.
- **SC-005**: block the NAS's internet for 20 minutes; the health view flags it within 15 minutes.
- **SC-007**: run the initial backfill; compare monthly totals with the myenergi app (within 2%).
- **SC-008**: export a year of daily data per
  [contracts/export-format.md](contracts/export-format.md) and open it in a spreadsheet.
- **SC-009**: `git grep` for the API key and serial returns nothing.
- **SC-011**: fill the data volume above the threshold (or lower the threshold temporarily); the health view shows the storage warning within 1 hour.
- **Idempotency (FR-013)**: run the backfill again; point counts do not change.
- **Read-only (FR-017)**: importer unit tests assert only GET requests are sent.

## 4. Tests
Run the importer tests (`pytest`), `yamllint`, Home Assistant `check_config`, and the Flux
query tests for the solar-share rule and daylight-saving days.
