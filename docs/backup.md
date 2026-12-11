# Backup and restore (FR-019, research.md R6)

**Only the InfluxDB snapshot is backed up.** Everything else can be rebuilt from the repository, from
`compose/.env` and from the myenergi cloud (decision of 2026-12-11, see `decisions.md`). A snapshot
is written daily into its own shared folder, `backups`, and Hyper Backup copies that folder off the
NAS and keeps several versions of it.

## What is and is not backed up

| Data | Backed up? | If lost |
|---|---|---|
| InfluxDB: live power values (including the Harvi's per-phase data), the `health` bucket with the gap records, the summaries, the history, plus users, tokens and tasks | **yes** (the snapshot) | restore the snapshot (section 3) |
| `repo/` (project files) | no | in Git and on the workstation |
| `compose/.env` | no | the workstation copy is the source of truth; keep a second copy in the household's password manager (hub serial, myenergi API key, InfluxDB and Grafana credentials are not recoverable from the snapshot) |
| Grafana (`grafana/data`) | no | dashboards are provisioned from the repo; recreate the household's viewer account and the admin password |
| Home Assistant (`homeassistant/`) | no | owner account, the InfluxDB and myenergi integrations and the entity policy are set up again (section 4, step 5) |
| Importer data (`importer/`) | no | only progress files; `backfill` re-reads the cloud history |

The cloud history (2021-02 onwards) can be re-imported with `backfill`, but the live series and the
gap records exist only in InfluxDB, which is why the snapshot is the one thing that must survive.

## 1. The `backups` shared folder

Once: in DSM **Control Panel → Shared Folder → Create**, name `backups`, restricted to the admin
accounts (the snapshot contains the users and tokens of InfluxDB), then over SSH:

```sh
mkdir -p /volume1/backups/influxdb
```

Adjust `/volume1` if the shared folder is on another volume.

## 2. Daily snapshot and Hyper Backup

Create a DSM **Task Scheduler → Create → Scheduled Task → User-defined script** task (user `root`,
daily, for example 03:30 after the importer `repair` job):

```sh
cd /volume1/docker/homeautomation/repo
set -e
docker compose --env-file compose/.env -f compose/docker-compose.yml exec -T influxdb sh -c 'rm -rf /tmp/influx-backup && influx backup /tmp/influx-backup -t "$DOCKER_INFLUXDB_INIT_ADMIN_TOKEN"'
rm -rf /volume1/backups/influxdb/latest.new
docker cp homeautomation-influxdb-1:/tmp/influx-backup /volume1/backups/influxdb/latest.new
docker compose --env-file compose/.env -f compose/docker-compose.yml exec -T influxdb rm -rf /tmp/influx-backup
rm -rf /volume1/backups/influxdb/latest
mv /volume1/backups/influxdb/latest.new /volume1/backups/influxdb/latest
```

(`DOCKER_INFLUXDB_INIT_ADMIN_TOKEN` is set in the container from `INFLUXDB_ADMIN_TOKEN`.) The snapshot
is written to a temporary folder first and replaces `latest` only when the whole command succeeded, so
a failed run leaves the previous snapshot in place. It takes a minute or less and the stack keeps
running. Send the run details by email on abnormal termination, or check the run result in Task
Scheduler after the first night.

In **Hyper Backup** back up the **`backups`** shared folder only, scheduled after the snapshot (for
example 04:00), with these settings:

- **client-side encryption**, and keep its password in the household's password manager (the
  snapshot holds the InfluxDB users and tokens);
- **backup rotation** enabled with the number of versions you want to keep (for example Smart
  Recycle or the last 14 versions): the history of snapshots is kept by Hyper Backup, so the script
  does not date them;
- a destination that is not the same NAS volume (a USB drive, another NAS or a cloud target).

## 3. Restore the InfluxDB data

1. If the stack runs, stop it: `docker compose ... down`. Empty `influxdb/data` and `influxdb/config`
   under the volume root (the old database is replaced).
2. Put the snapshot back: restore the `backups` folder (or the version you want) with Hyper Backup,
   then start only InfluxDB with the same `compose/.env`:
   `docker compose ... up -d influxdb`, and wait about two minutes.
3. Copy the snapshot into the container and restore it:

   ```sh
   docker cp /volume1/backups/influxdb/latest homeautomation-influxdb-1:/tmp/restore
   docker compose --env-file compose/.env -f compose/docker-compose.yml exec influxdb sh -c 'influx restore /tmp/restore --full -t "$DOCKER_INFLUXDB_INIT_ADMIN_TOKEN"'
   ```

   The new instance was initialised with the admin token of `compose/.env`, which the container
   exposes as `DOCKER_INFLUXDB_INIT_ADMIN_TOKEN`. The restore replaces the users, tokens and tasks with those of the snapshot, so the other tokens in
   `compose/.env` work again afterwards.
4. Restart InfluxDB (`docker compose ... restart influxdb`), check `... exec influxdb sh
   /docker-entrypoint-initdb.d/setup-tasks.sh list` shows the six tasks (register them with
   `setup-tasks.sh` if it is empty), and start the other services.

## 4. Rebuild from scratch (new or empty NAS)

1. Install Container Manager and recreate the shared folders (`docker`, `backups`); follow
   `docs/nas-setup.md` sections 1 to 4: sync the project, put `compose/.env` back (from the
   workstation or the password manager), create the data folders, start the stack.
2. Restore the InfluxDB snapshot (section 3).
3. Run `backfill` for the history that is newer than the snapshot, or the `repair` command if the
   gap is under 7 days (`docs/nas-setup.md` sections 7 and 8).
4. Create the Grafana viewer account and set the admin password.
5. Set up Home Assistant again (`docs/nas-setup.md` section 6): owner account, long-lived token, the
   InfluxDB integration (URL `http://127.0.0.1:8086`, bucket `energy_raw`, the Home Assistant token), then
   `setup_myenergi.py` and `verify_entity_policy.py`.
6. Schedule the `repair` job and the snapshot job again in Task Scheduler, and Hyper Backup for
   `backups`.

## 5. Restore test

| Part | Result |
|---|---|
| Backup of a throwaway InfluxDB 2.7.12 holding 5,000 `myenergi_minute` points, restored with `influx restore --full` into a second throwaway container | **Done 2026-12-09**: `energy_raw` count 5000 in the source and 5000 after the restore |
| The snapshot sequence of section 2 (`backup` to a temporary folder, `docker cp`, swap) and the restore of section 3 (`docker cp`, `restore --full`) on throwaway containers | **Done 2026-12-11**: the points written were the points counted after the restore |
| The Hyper Backup task lists only the `backups` shared folder, with encryption and rotation | **Open: to be confirmed by the household on the NAS** (Hyper Backup → task → *Backup source*) |
| Restore on the NAS from the real snapshot into a throwaway container | **Open**: after the first scheduled snapshot, restore it into a second container and compare the `energy_raw` count (query in `docs/validation-results.md`) |
