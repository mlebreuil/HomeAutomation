# Backup and restore (FR-019, research.md R6)

**Only the InfluxDB snapshot is backed up.** Everything else can be rebuilt from the repository, from
`compose/.env` and from the myenergi cloud (decision of 2026-12-11, see `decisions.md`). A snapshot
is written daily into its own shared folder, `backups`, and Hyper Backup copies that folder off the
NAS and keeps several versions of it.

## What is and is not backed up

| Data | Backed up? | If lost |
|---|---|---|
| InfluxDB: live power values (including the Harvi's per-phase data), the `health` bucket with the gap records, the summaries, the history, plus users, tokens and tasks | **yes** (the snapshot) | restore the snapshot (section 4) |
| `repo/` (project files) | no | in Git and on the workstation |
| `compose/.env` | no | the workstation copy is the source of truth; keep a second copy in the household's password manager (hub serial, myenergi API key, InfluxDB and Grafana credentials are not recoverable from the snapshot) |
| Grafana (`grafana/data`) | no | dashboards are provisioned from the repo; recreate the household's viewer account and the admin password |
| Home Assistant (`homeassistant/`) | no | owner account, the InfluxDB and myenergi integrations and the entity policy are set up again (section 5, step 5) |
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

## 2. The backup token must be an operator token

`influx backup` also downloads InfluxDB's users, tokens and tasks, which InfluxDB only allows for an
**operator token**. The token created at the first start (`INFLUXDB_ADMIN_TOKEN`) is one. An
all-access token (for example one created later in the UI) is not, and the backup then fails with
`failed to backup metadata: ... 401 unauthorized: read:authorizations is unauthorized`. The snapshot
command of section 3 is the quickest check of which kind you have.

If `INFLUXDB_ADMIN_TOKEN` in `compose/.env` is not an operator token, create one with InfluxDB's
recovery command. It works on the database file, so **InfluxDB must be stopped** (a few minutes of
live data are then missing; choose a quiet time, the `repair` job fills the history afterwards):

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml stop influxdb
sudo docker run --rm -v /volume1/docker/homeautomation/influxdb/data:/var/lib/influxdb2 influxdb:2.7.12 \
  influxd recovery auth create-operator --bolt-path /var/lib/influxdb2/influxd.bolt \
  --org <INFLUXDB_ORG> --username <INFLUXDB_ADMIN_USER> 2>&1 \
  | grep "Recovery Token" | sed 's/\[.*//' | grep -o '[A-Za-z0-9_=-]\{40,\}' | head -1
```

Use the values of `INFLUXDB_ORG` and `INFLUXDB_ADMIN_USER` from `compose/.env`, and the same image tag as
`compose/docker-compose.yml`. The command prints one line, the new token. Do not run it without the
`grep` filter: the raw output lists **every** token of the database. Put the printed value into the
workstation `compose/.env` as `INFLUXDB_ADMIN_TOKEN`, wait for the sync, and start InfluxDB again
(`... up -d influxdb`, which recreates it with the new value; the existing tokens keep working). Check
that `ls -l influxdb/data/influxd.bolt` still shows the same owner as before (do not run the container
as root).

## 3. Daily snapshot and Hyper Backup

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

## 4. Restore the InfluxDB data

The snapshot files are written by root and are readable by root only; use `sudo` to read or copy them.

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

## 5. Rebuild from scratch (new or empty NAS)

1. Install Container Manager and recreate the shared folders (`docker`, `backups`); follow
   `docs/nas-setup.md` sections 1 to 4: sync the project, put `compose/.env` back (from the
   workstation or the password manager), create the data folders, start the stack.
2. Restore the InfluxDB snapshot (section 4).
3. Run `backfill` for the history that is newer than the snapshot, or the `repair` command if the
   gap is under 7 days (`docs/nas-setup.md` sections 7 and 8).
4. Create the Grafana viewer account and set the admin password.
5. Set up Home Assistant again (`docs/nas-setup.md` section 6): owner account, long-lived token, the
   InfluxDB integration (URL `http://127.0.0.1:8086`, bucket `energy_raw`, the Home Assistant token), then
   `setup_myenergi.py` and `verify_entity_policy.py`.
6. Schedule the `repair` job and the snapshot job again in Task Scheduler, and Hyper Backup for
   `backups`.

## 6. Restore test

| Part | Result |
|---|---|
| Backup of a throwaway InfluxDB 2.7.12 holding 5,000 `myenergi_minute` points, restored with `influx restore --full` into a second throwaway container | **Done 2026-12-09**: `energy_raw` count 5000 in the source and 5000 after the restore |
| The snapshot sequence of section 3 (`backup` to a temporary folder, `docker cp`, swap) and the restore of section 4 (`docker cp`, `restore --full`) on throwaway containers | **Done 2026-12-11**: the points written were the points counted after the restore |
| `influx backup` with an all-access token fails with `read:authorizations is unauthorized`; after `influxd recovery auth create-operator` (InfluxDB stopped) the backup works and the other tokens still work | **Done 2026-12-11** on a throwaway instance; the same error was seen on the NAS |
| The Hyper Backup task is configured for the `backups` shared folder | **Done 2026-12-11**, confirmed by the household |
| The snapshot task on the NAS (with the operator token) | **Done 2026-12-11**: it ran twice without error and wrote the snapshot into `backups/influxdb/latest` (running it again simply replaces it) |
| Integrity check of the snapshot files (manifest versus files, `gzip -t`) | **Open**: the files are readable by root only, so run the check with `sudo sh -s` |
| Restore of a real snapshot into a throwaway container, comparing the `energy_raw` counts | **Open, planned by the household**: a real restore test later; for reference, `energy_raw` held 32,388,205 `myenergi_minute` points up to 2026-12-01 (2,119 daily and 71 monthly summaries) |
