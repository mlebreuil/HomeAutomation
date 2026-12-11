# NAS setup: Synology, the stack and Home Assistant

Use a Synology Drive sync task to copy the project from the workstation to the NAS. The project
files live in `repo/`; persistent service data lives alongside that folder, outside the sync
destination. The stack definition is `compose/docker-compose.yml`; Home Assistant reads its YAML
configuration from `homeassistant/` in this repository. Its `.storage` directory (UI-managed
integration entries and their credentials) lives in the persistent NAS data folder and outside Git.

Paths below assume the shared folder `/volume1/docker/homeautomation`; adjust `/volume1` and the
base path to the value of `NAS_VOLUME_ROOT` in `compose/.env`. Every `docker` command is run over
SSH with `sudo`.

Steps: [requirements](#1-requirements) → [sync](#2-sync-the-project) →
[environment and folders](#3-environment-file-and-data-folders) →
[start the stack](#4-start-or-update-the-stack) →
[InfluxDB tokens](#5-influxdb-tokens-and-tasks) →
[Home Assistant](#6-home-assistant) → [history](#7-import-the-history-and-build-the-summaries) →
[daily repair](#8-daily-repair).

## 1. Requirements

- Synology Container Manager is installed, and `sudo docker compose version` works over SSH with
  the existing NAS admin account.
- Synology Drive Server is set up, with a workstation sync task that can write to the shared folder.
- A shared folder such as `docker/homeautomation` for the project and the service data, and a
  second shared folder `backups` for the InfluxDB snapshots, which are the only data that is backed
  up (see [backup.md](backup.md)).
- Network-perimeter security is the household operator's responsibility. Configure the NAS firewall
  and router so the NAS and its services are reachable only from the home network; do not create
  internet-facing port forwards for SSH, Home Assistant, Grafana or InfluxDB. This project does not
  configure or verify those rules.
- All Compose services use host networking, so they use the NAS DNS configuration and bind directly
  to ports 8123 (Home Assistant), 3000 (Grafana) and 8086 (InfluxDB); those ports must be free.
  Services reach InfluxDB at `127.0.0.1:8086`, and there are no Compose `ports:` mappings. For
  putting them behind the DSM reverse proxy and firewall, see
  [reverse-proxy-and-firewall.md](reverse-proxy-and-firewall.md) (assessment, not applied).
- Memory: the stack needs about 2.5 GiB of the NAS's RAM at its peak. InfluxDB alone takes about
  1.1 GiB for the first minutes after a start (it opens one shard per week of history) and then
  about 0.7 GiB; its container limit is 1.5 GiB with no swap. Do not run other heavy containers on
  a NAS with 4 GB or less. See [decisions.md](decisions.md) (operational findings).

## 2. Sync the project

Create a one-way sync task from the project folder on the workstation to
`docker/homeautomation/repo/` on the NAS. Keep the directory structure intact: Compose uses paths
relative to its file and builds the importer from its source directory. Use `repo/` only for project
files; do not use `docker/homeautomation/` as the destination, because it also holds persistent
service data.

`compose/.env` is git-ignored and **the workstation copy is the source of truth**: it is synced to the
NAS together with the rest of `repo/`. Edit it on the workstation only, because the next sync
overwrites any change made on the NAS. It holds every token and the myenergi API key, so:

- restrict the NAS shared folder `docker` to the admin accounts that need it (DSM Control Panel →
  Shared Folder → Permissions), and keep the workstation disk encrypted;
- exclude any legacy `homeassistant/secrets.yaml` from the sync task (a new one is no longer
  required), and never commit `compose/.env`;
- the file is not part of the Synology backup (only the InfluxDB snapshot is): keep a second copy in
  the household's password manager, see [backup.md](backup.md).

## 3. Environment file and data folders

On the workstation, create the environment file from the template (only when `compose/.env` does not
exist yet, because `cp` overwrites it), fill in the values, and let Synology Drive sync it:

```sh
cp compose/.env.example compose/.env
```

`NAS_VOLUME_ROOT` is the shared folder on the NAS, not the `repo/` subdirectory:

```text
NAS_VOLUME_ROOT=/volume1/docker/homeautomation
```

If a value contains a literal `$`, put it in single quotes so Compose and the shell do not
interpret it as a variable. Once the file has synced, check on the NAS that it arrived and that only
its owner can read it (a sync can reset the mode, so repeat this after a change if the listing
shows more than `-rw-------`):

```sh
ls -l /volume1/docker/homeautomation/repo/compose/.env
sudo chmod 600 /volume1/docker/homeautomation/repo/compose/.env
```

Create the bind-mount folders before the first start; `mkdir -p` leaves
existing data untouched. Grafana runs as UID 472 and the importer as UID/GID 10001, so the `chown`
commands give them their own data folders (nothing else is changed):

```sh
mkdir -p /volume1/docker/homeautomation/influxdb/data \
  /volume1/docker/homeautomation/influxdb/config \
  /volume1/docker/homeautomation/grafana/data \
  /volume1/docker/homeautomation/homeassistant \
  /volume1/docker/homeautomation/importer
sudo chown -R 472:0 /volume1/docker/homeautomation/grafana/data
sudo chown -R 10001:10001 /volume1/docker/homeautomation/importer
sudo chmod u+rwx /volume1/docker/homeautomation/grafana/data /volume1/docker/homeautomation/importer
```

## 4. Start or update the stack

Run this for the first start and again after every update (let Synology Drive finish syncing first):

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml config --quiet
sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml build importer
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml up -d
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml ps
```

- `config --quiet` validates the Compose file and its variable substitutions without printing the
  resolved configuration, which can contain secrets.
- `build importer` builds the importer image from `../importer`; it does not run it. `--profile jobs`
  includes this normally inactive service. Its `network: host` build setting lets `pip install` use
  the NAS network. Rebuild only when importer source, `Dockerfile` or `pyproject.toml` changed.
- `up -d` creates or updates the regular services. It does not start the importer, which belongs to
  the `jobs` profile. A container reads `compose/.env` only when it is **created**: after changing
  `.env`, add `--force-recreate` to the service (for example `up -d --force-recreate influxdb`).
- After changing `homeassistant/configuration.yaml` or a package, restart Home Assistant:
  `sudo docker compose --env-file compose/.env -f compose/docker-compose.yml restart homeassistant`.
- InfluxDB takes one to two minutes to answer after a start.

## 5. InfluxDB tokens and tasks

On its first start InfluxDB creates the buckets (`energy_raw`, `energy_hourly`, `energy_daily`,
`energy_monthly`, `health`) and one scoped token per consumer. The tokens are written to
`${NAS_VOLUME_ROOT}/influxdb/data/consumer-tokens.env` (mode 600) and are never logged:

```sh
sudo cat /volume1/docker/homeautomation/influxdb/data/consumer-tokens.env
```

Copy the four values into `compose/.env` **on the workstation** (`INFLUXDB_TOKEN_HOMEASSISTANT`,
`INFLUXDB_TOKEN_IMPORTER`, `INFLUXDB_TOKEN_GRAFANA`, `INFLUXDB_TOKEN_TASKS`) and wait for the sync to
finish (compare the last characters of a token on both sides if in doubt). Then delete the token file
and recreate the services on the NAS:

```sh
sudo rm /volume1/docker/homeautomation/influxdb/data/consumer-tokens.env
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml up -d --force-recreate
```

Then register the InfluxDB tasks (normalisation, gap detection, health status and the hourly, daily
and monthly summaries). The command creates or updates each task by name, so it is safe to repeat,
and you run it again after changing a task file or a map:

```sh
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml exec influxdb sh /docker-entrypoint-initdb.d/setup-tasks.sh
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml exec influxdb sh /docker-entrypoint-initdb.d/setup-tasks.sh list
```

`list` must show six active tasks. If a task is created but not listed, the `tasks` token lacks
`read:tasks` and the script stops with an error.

The init scripts run only when InfluxDB is first initialised. On an existing installation, after
adding a bucket or changing token permissions:

- `exec influxdb sh /docker-entrypoint-initdb.d/setup-buckets.sh` creates missing buckets, applies
  retention, and writes a **new** `consumer-tokens.env` with new tokens for all four consumers
  (old tokens stay valid until deleted under Load Data → API Tokens).
- `exec influxdb sh /docker-entrypoint-initdb.d/create-tasks-token.sh` creates only a new `tasks`
  token and prints it as `INFLUXDB_TOKEN_TASKS=...`.

Put the new values in the workstation `compose/.env`, wait for the sync, recreate InfluxDB, delete the
tasks you replaced, and register them again. `energy_raw` and the summary buckets keep their data indefinitely (retention **Never**);
`health` keeps 365 days.

The NAS data volume is mounted read-only into Home Assistant at `/data-volume` for the free-space
probe. The Flux task tests run on the workstation with `scripts/run-flux-tests.sh` (Docker).

## 6. Home Assistant

### First start

1. Wait for Home Assistant to finish starting, then open `http://<nas>:8123` and create the **owner
   account**. Its first start needs network access to download `pymyenergi`; if it cannot reach
   PyPI, check DNS and internet access from the running container.
2. Create a **long-lived access token**: profile page (bottom left) → **Security** →
   **Long-Lived Access Tokens** → *Create token*. It is shown once.
3. On the workstation, add it to `compose/.env` as `HOMEASSISTANT_API_TOKEN`. The setup scripts run
   from the workstation and read that file; Compose on the NAS ignores the variable.

### Connect Home Assistant to InfluxDB

The InfluxDB connection must be a UI integration. `configuration.yaml` keeps only the supported YAML
options (entity filter and measurement name); the connection keys (`api_version`, `host`, `port`,
`ssl`, `token`, `organization`, `bucket`) are not valid in the YAML import and raise
`deprecated_yaml_import_issue_invalid_config`.

In Home Assistant: **Settings → Devices & services → Add integration → InfluxDB**, choose
InfluxDB 2.x, and enter:

- **URL**: `http://127.0.0.1:8086`
- **Organization**: `INFLUXDB_ORG` from `compose/.env`
- **Bucket**: `energy_raw`
- **Token**: `INFLUXDB_TOKEN_HOMEASSISTANT` from `compose/.env`
- **Verify SSL**: disabled (the services use HTTP over host networking)

If an InfluxDB entry already exists, reconfigure it (URL `http://127.0.0.1:8086`) instead of adding a
duplicate. The `influxdb:` block in `configuration.yaml` holds only `override_measurement` and the
`include` filter; the entry and its token are stored in `.storage` on the persistent volume. Old
`influxdb_token` and `influxdb_org` keys in a legacy `secrets.yaml` are no longer used: remove them
only after the UI entry works and nothing else references them.

The include filter sends only `sensor.myenergi_helper_*` and the health probes (`sensor.health_*`,
`binary_sensor.health_*`) to InfluxDB. Raw integration entities may carry serial-bearing IDs or
non-energy metadata. Home Assistant stores `domain` and the entity object ID as separate tags: for
example `sensor.myenergi_helper_grid_import` becomes `domain=sensor`,
`entity_id=myenergi_helper_grid_import`. See the official
[InfluxDB integration documentation](https://www.home-assistant.io/integrations/influxdb/).

### Add the myenergi integration and apply the entity policy

Run these on the workstation from the project root. They install the setup dependencies in a virtual
environment outside the synced project, load the local `.env` and call the Home Assistant API on
the NAS:

```sh
mkdir -p "$HOME/.venvs"
python3 -m venv "$HOME/.venvs/homeautomation"
. "$HOME/.venvs/homeautomation/bin/activate"
python -m pip install -e "importer[setup]"
set -a; . compose/.env; set +a
HOMEASSISTANT_URL=http://<nas>:8123 python homeassistant/setup/setup_myenergi.py
HOMEASSISTANT_URL=http://<nas>:8123 python homeassistant/setup/verify_entity_policy.py
```

Replace `<nas>` with a hostname or IP reachable from the workstation.

- `setup_myenergi.py` creates the `myenergi` config entry through the config-flow API (hub serial
  and API key from the environment; nothing is printed; an existing entry is kept, so reruns are
  safe), sets the polling interval from `homeassistant/setup/entity-policy.yaml` (60 s), and
  disables every myenergi entity in the `number`, `select` and `switch` domains, which could change
  device settings (FR-017).
- `verify_entity_policy.py` exits non-zero if any such entity is enabled. Run it after every
  integration update.

### Limits to know about

- The integration's services (`myenergi_boost`, `myenergi_unlock`, ...) cannot be disabled. No
  automation or dashboard here uses them, and they must not be called.
- If the cloud refuses the key, the config flow reports `auth`. Regenerating the key in the myenergi
  portal invalidates the old one: update `compose/.env`, remove the entry in the Home Assistant UI
  and rerun `setup_myenergi.py`.

## 7. Import the history and build the summaries

The importer is a one-shot Compose job. `up -d` does not start it, and its `restart: "no"` policy
means Docker never restarts it. The InfluxDB `energy_raw` bucket must keep its data indefinitely
(retention **Never**; `setup-buckets.sh` applies this).

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml run --rm importer backfill
```

- The default start date is 2021-02-01 (from discovery); override with `--start-date YYYY-MM-DD`
  and, if needed, `--end-date`.
- Progress is saved after each successful day in `/data/backfill-progress.json` (on the host:
  `${NAS_VOLUME_ROOT}/importer/backfill-progress.json`). If the cloud rate-limits the run, it exits
  as partial; run the same command again to resume. A finished backfill returns immediately when run
  again, because its progress file says there is nothing left. To re-import a range (for example to
  check that no duplicates appear), use a separate progress file:
  `... run --rm importer backfill --start-date 2026-11-01 --end-date 2026-11-30 --progress-file /data/recheck.json`.
  Writing the same point again overwrites it, so counts do not change. Delete the extra progress file
  afterwards.
- It makes one history request per day, so the full history takes a while.

After the backfill, build the hourly, daily and monthly summaries for the imported history, one month
per step (several minutes; it can restart from any month):

```sh
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml exec influxdb sh /docker-entrypoint-initdb.d/setup-tasks.sh backfill-summaries 2021-02
```

## 8. Daily repair

`repair` re-reads the last 7 days of cloud history, fills outage gaps and marks them `repaired`. Run
it manually when needed:

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml run --rm importer repair
```

To run it daily, create a **User-defined script** task in DSM **Control Panel → Task Scheduler →
Create → Scheduled Task**, as `root`, with a daily time, and the same command without `sudo`. The
task runs once and exits; it does not leave a container running. The stack, including InfluxDB, must
be running. Check the Task Scheduler run result if a scheduled run fails. Schedule the InfluxDB
snapshot (see [backup.md](backup.md)) after it, and Hyper Backup for the `backups` shared folder after
that.

## Deployment checklist

- [ ] Container Manager is installed and `sudo docker compose version` works over SSH
- [ ] Synology Drive sync task copies workstation project files to `docker/homeautomation/repo/`
- [ ] `compose/.env` is edited on the workstation only and synced; on the NAS it has mode 600, and the `docker` shared folder is restricted to admins
- [ ] Any legacy `homeassistant/secrets.yaml` is excluded from the sync
- [ ] The `backups` shared folder exists, the daily InfluxDB snapshot task runs, and Hyper Backup copies only that folder (encrypted, with rotation)
- [ ] Compose configuration validates and the stack starts
- [ ] Consumer tokens are in `compose/.env`, `consumer-tokens.env` is deleted, and `setup-tasks.sh list` shows six active tasks
- [ ] Home Assistant has the InfluxDB and myenergi integrations, and `verify_entity_policy.py` passes
- [ ] The backfill and `backfill-summaries` have run
