# Backup and restore (FR-019, research.md R6)

Everything persistent is under `NAS_VOLUME_ROOT` (for example `/volume1/docker/homeautomation`):
`influxdb/`, `grafana/`, `homeassistant/`, `importer/`. Secrets (`compose/.env`) are not in the
repository: keep a copy in the household's password manager.

## 1. File-level backup (Synology)

In **Hyper Backup** (or the household's existing backup task) back up the shared folder that
contains `NAS_VOLUME_ROOT`: with `NAS_VOLUME_ROOT=/volume1/docker/homeautomation` that is the
**`docker`** shared folder (`/volume1/docker`). Hyper Backup selects whole shared folders; if the
version in use also lets you pick a subfolder, `docker/homeautomation` is enough. It covers the data
folders (`influxdb/`, `grafana/`, `homeassistant/`, `importer/`) and `repo/`, and schedule it daily.
A file copy of a running InfluxDB can be inconsistent, so it is complemented by the dump below.

`repo/compose/.env` holds the tokens and the myenergi API key, so it ends up in the backup: use
**client-side encryption** on the backup task and keep the password in the household's password
manager. Without the data folders and `.env` a restore cannot reconnect the services.

## 2. Consistent InfluxDB backup

`influx backup` writes a consistent snapshot to `influxdb/backups/` under the volume root (inside
the backed-up folder). Run it daily by a DSM **Task Scheduler** user-defined script (as `root`),
shortly before the Synology backup:

```sh
cd /volume1/docker/homeautomation/repo
docker compose --env-file compose/.env -f compose/docker-compose.yml exec -T influxdb \
  sh -c 'rm -rf /var/lib/influxdb2/backups/latest && influx backup /var/lib/influxdb2/backups/latest -t "$DOCKER_INFLUXDB_INIT_ADMIN_TOKEN"'
```

(`DOCKER_INFLUXDB_INIT_ADMIN_TOKEN` is set in the container from `INFLUXDB_ADMIN_TOKEN`.) The
snapshot ends up in `${NAS_VOLUME_ROOT}/influxdb/data/backups/latest`, which the file-level
backup copies.

## 3. Restore

1. Stop the stack (`docker compose ... down`) and empty `influxdb/data` and `influxdb/config`.
2. Start only InfluxDB with the same `compose/.env`, then restore the snapshot:
   `docker compose ... exec influxdb influx restore /var/lib/influxdb2/backups/latest --full -t <admin token>`.
3. Start the other services; re-register the tasks
   (`... exec influxdb sh /docker-entrypoint-initdb.d/setup-tasks.sh`) if `influx task list` is empty.

## 4. Restore test

| Part | Result |
|---|---|
| Backup of a throwaway InfluxDB 2.7.12 holding 5,000 `myenergi_minute` points, restored with `influx restore --full` into a second throwaway container | **Done 2026-12-09**: `energy_raw` count 5000 in the source and 5000 after the restore |
| The Synology backup task lists the volume root | **Open: to be confirmed by the household on the NAS** (Hyper Backup → task → *Backup source*) |
| Restore on the NAS from the real snapshot | **Open**: repeat the comparison of the `energy_raw` count (query in section 2 of `docs/validation-results.md`) once after go-live |
