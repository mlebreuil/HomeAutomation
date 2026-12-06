# Setting up Home Assistant for myenergi

The stack definition is in `compose/docker-compose.yml`; Home Assistant reads its YAML
configuration from `homeassistant/` in this repository. Its `.storage` directory, including
UI-managed integration entries and their credentials, lives in the persistent NAS config volume
and outside Git.

## One-time bootstrap

This guide assumes the project has been synced to the NAS, `compose/.env` has been created there,
and `NAS_VOLUME_ROOT` in the NAS `.env` points to the shared data folder. Do not sync the secret
environment file or any existing legacy `homeassistant/secrets.yaml` from the workstation.

1. Over SSH, start the stack from the synced project root:

   ```sh
   cd /volume1/docker/homeautomation/repo
   mkdir -p /volume1/docker/homeautomation/influxdb/data \
     /volume1/docker/homeautomation/influxdb/config \
     /volume1/docker/homeautomation/grafana/data \
     /volume1/docker/homeautomation/homeassistant \
     /volume1/docker/homeautomation/importer
   sudo chown -R 472:0 /volume1/docker/homeautomation/grafana/data
   sudo chown -R 10001:10001 /volume1/docker/homeautomation/importer
   sudo chmod u+rwx /volume1/docker/homeautomation/grafana/data
   sudo chmod u+rwx /volume1/docker/homeautomation/importer
   sudo docker compose --env-file compose/.env -f compose/docker-compose.yml config --quiet
   sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml build importer
   sudo docker compose --env-file compose/.env -f compose/docker-compose.yml up -d
   sudo docker compose --env-file compose/.env -f compose/docker-compose.yml ps
   ```

   The `mkdir -p` command creates the host directories required by the persistent bind mounts.
   Replace `/volume1/docker/homeautomation` with the `NAS_VOLUME_ROOT` value from `compose/.env`.
   It does not remove or alter existing data.
   The `chown` commands assign Grafana (UID 472) and the importer (UID/GID 10001) as the owners
   of their respective data directories. `chmod u+rwx` grants each owner read, write and directory
   traversal permissions. These commands affect only those two data directories.

   `config --quiet` validates the Compose configuration without printing resolved secrets.
   `build importer` builds the optional importer image; the `jobs` profile includes it in the
   build. Its `network: host` setting applies only during the build so pip can reach PyPI. It
   does not change the running services' network. `up -d` starts the regular services in the
   background; the importer is an on-demand job and does not start here. `ps` shows service
   status. The Home Assistant first start also needs network access to download `pymyenergi`;
   if it cannot resolve or reach PyPI, check DNS and internet access from the running container.
2. Wait for Home Assistant to finish starting, then open `http://<nas>:8123` and create the
   **owner account** on the onboarding screen.
3. Create a **long-lived access token**: profile page (bottom left) → **Security** tab →
   **Long-Lived Access Tokens** → *Create token*. The token is shown once; save it securely.
4. On the workstation, add the token to the local, gitignored `compose/.env` as
   `HOMEASSISTANT_API_TOKEN`. The setup scripts run from the workstation and read this local
   file; the token is not needed by Compose on the NAS. Keep it out of the Synology Drive sync.

## Add the integration and apply the entity policy

### Configure the InfluxDB connection

Home Assistant's InfluxDB connection must be configured as a UI integration. The current
`configuration.yaml` keeps only supported YAML options such as the entity filter and measurement
name. The connection keys (`api_version`, `host`, `port`, `ssl`, `token`, `organization`, and
`bucket`) are not valid in the YAML import and trigger
`deprecated_yaml_import_issue_invalid_config`.

The stack uses host networking so its containers use the NAS DNS configuration. Apply the
networking change before adding or reconfiguring this UI entry. On an existing installation, sync
the updated Compose file to the NAS, then run:

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml config --quiet
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml up -d
```

`up -d` recreates the services with host networking; no image rebuild is needed. Replace
`/volume1/docker/homeautomation` if it differs from `NAS_VOLUME_ROOT`.

In Home Assistant, open **Settings → Devices & services → Add integration → InfluxDB**, choose
InfluxDB 2.x, and enter:

- **URL**: `http://127.0.0.1:8086`
- **Organization**: the value of `INFLUXDB_ORG` in the NAS `compose/.env`
- **Bucket**: `energy_raw`
- **Token**: the value of `INFLUXDB_TOKEN_HOMEASSISTANT` in the NAS `compose/.env`
- **Verify SSL**: disabled (the Compose services use HTTP over host networking)

If an InfluxDB entry already exists, reconfigure it instead of creating a duplicate, and change
its URL to `http://127.0.0.1:8086`.

The `influxdb:` block should contain only `override_measurement` and the `include` filter. Home
Assistant stores the connection entry in `.storage`, which is already on the persistent NAS
config volume. The old `influxdb_token` and `influxdb_org` keys in a legacy `secrets.yaml` are no
longer used; keep that file excluded from sync and remove those keys only after confirming the UI
entry works and they have no other references.

The current include filter is intentionally limited to `sensor.myenergi_helper_*` and
`health_*` entities. The helper package exposes the stable energy totals and per-phase values;
raw integration entities may include serial-bearing IDs or non-energy metadata and are not sent
to InfluxDB. Home Assistant stores `domain` and the entity object ID separately as InfluxDB tags:
for example, `sensor.myenergi_helper_grid_import` is stored with `domain=sensor` and
`entity_id=myenergi_helper_grid_import`. Existing InfluxDB points are retained. After Synology
Drive syncs changes to
`configuration.yaml` or `packages/`, restart Home Assistant to apply them:

```sh
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml restart homeassistant
```

The official [InfluxDB integration documentation](https://www.home-assistant.io/integrations/influxdb/)
covers the config flow and the additional YAML options.

Run these commands on the workstation, from the project root. They install the setup dependencies
in a virtual environment outside the synced project, then load the local `.env` and call the
Home Assistant API on the NAS:

```sh
mkdir -p "$HOME/.venvs"
python3 -m venv "$HOME/.venvs/homeautomation"
. "$HOME/.venvs/homeautomation/bin/activate"
python -m pip install -e "importer[setup]"
set -a; . compose/.env; set +a
HOMEASSISTANT_URL=http://<nas>:8123 python homeassistant/setup/setup_myenergi.py
HOMEASSISTANT_URL=http://<nas>:8123 python homeassistant/setup/verify_entity_policy.py
```

Replace `<nas>` with the NAS hostname or IP address reachable from the workstation. If any
`.env` value contains a literal `$`, put that value in single quotes so Compose and the shell do
not interpret it as a variable.

`setup_myenergi.py`:

- creates the `myenergi` config entry through Home Assistant's config-flow API (hub serial and
  API key from the environment; nothing is printed). An existing entry is kept, so reruns are
  safe;
- sets the polling interval from `homeassistant/setup/entity-policy.yaml` (60 s);
- disables every myenergi entity in the `number`, `select` and `switch` domains in the entity
  registry (these can change device settings: FR-017).

`verify_entity_policy.py` exits non-zero if any such entity is enabled. Run it after every
integration update.

Importer backfill and repair commands are separate one-shot jobs. Manual execution and daily
scheduling through Synology Task Scheduler are described in
[nas-prerequisites.md](nas-prerequisites.md#run-or-schedule-importer-jobs).

## Limits to know about

- The integration's services (`myenergi_boost`, `myenergi_unlock`, ...) cannot be disabled. They
  are not used by any automation or dashboard here and must not be called.
- The scripts talk to Home Assistant's REST and WebSocket APIs and have been exercised against
  the unit tests only until task T031 runs them on the NAS; record any needed fix there.
- If the cloud refuses the key, the config flow reports `auth`. Regenerating the key in the
  myenergi portal invalidates the old one: update `compose/.env` and rerun the setup script after
  removing the entry in the Home Assistant UI.
