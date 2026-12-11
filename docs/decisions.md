# Decisions

## Complexity Tracking review (plan.md, task T071)

Items to accept (constitution Principles III, V and VI):

| Item | Why it stays | Status |
|---|---|---|
| Custom importer (`importer/`) | Needed for discovery, backfill and gap repair; no maintained integration imports the vendor's history | **Awaiting the household's acceptance** |
| `ha-myenergi` set up by a committed script (`homeassistant/setup/`) | The config flow cannot be reviewed or reproduced by hand; the script keeps credentials in the environment | **Awaiting the household's acceptance** |
| InfluxDB connection as a Home Assistant UI config entry | Current Home Assistant no longer accepts connection keys in YAML; filters stay in YAML | **Awaiting the household's acceptance** |
| Importer as an extra one-shot container | Avoids custom code inside Home Assistant | **Awaiting the household's acceptance** |
| Health probes by `curl` and `df` (command line sensors) instead of the `ping` and `systemmonitor` integrations | Both integrations are configured only through the UI in current Home Assistant; the command line sensors keep the probes in version-controlled YAML | **Awaiting the household's acceptance** |

Record the date and the person who accepted each item here; this is a household decision and is
not made by the implementation.

## Operational findings on the NAS (2026-12-09 and 2026-12-10)

- **InfluxDB memory.** About 5 years of weekly shards make 316 shards, and opening them needs about
  1.1 GiB for the first 1 to 2 minutes; afterwards InfluxDB settles at 0.7 GiB. The first limit of
  1 GiB led to out-of-memory kills and a frozen NAS. The compose file now sets `mem_limit` and
  `memswap_limit` to 1536m (no swap, so a runaway process is killed instead of thrashing the NAS),
  `GOMEMLIMIT` 700MiB, one concurrent compaction, and query memory caps with a concurrency of 10
  (InfluxDB refuses to start when concurrency times the initial query memory exceeds the total).
  Merging the raw shards (for example 90-day shards) would lower both figures; it was not needed.
- **The `tasks` token needs `read:tasks`.** With only `write:tasks`, `influx task list` returns an
  empty list, so `setup-tasks.sh` created a new copy of every task on each run (37 copies at the
  worst) and its delete loop removed nothing. The token now has both permissions, and
  `setup-tasks.sh` stops with an error when a task it created is not visible. The tasks token also
  needs read access to the summary buckets: without it the bucket lookup fails with "could not find
  bucket". `setup-buckets.sh` and `create-tasks-token.sh` create it correctly.
- **Existing installs.** `setup-buckets.sh` only runs when InfluxDB is first initialised. Buckets
  added later need it to be run again, followed by new `tasks` and `grafana` tokens in `compose/.env`
  and `up -d --force-recreate` (the container reads `.env` only when it is created).
- **Gap detection at the window edge.** A gap that was already open when the 2-day window started
  used the moving window edge as its start, so every run wrote another record (782 in all). Such
  gaps are now skipped; the run that saw their real start has already recorded them.

## Backup scope (FR-019, 2026-12-11)

Only the InfluxDB snapshot is backed up: `influx backup` runs daily from DSM Task Scheduler into the
`backups` shared folder, and Hyper Backup copies that folder (encrypted, with rotation, off the NAS
volume). The project files, `compose/.env`, Grafana, Home Assistant and the importer data are not
backed up; `docs/backup.md` lists how each is rebuilt, and how to restore from scratch.

- **Why this is enough.** The snapshot holds everything that cannot be re-created: the live power
  values (the cloud keeps no per-phase live data, and none for the Harvi), the `health` bucket with
  the gap records, and InfluxDB's users, tokens and tasks. The cloud history can be re-imported with
  `backfill`; the summaries are recomputed by the tasks.
- **FR-019** says the system must include its data in the household's existing backup. It is read
  as: the data that cannot be rebuilt is included. The data folders are left out on purpose, because a
  file copy of a running InfluxDB can be inconsistent. The household accepts that Home Assistant has to be
  set up again after a loss (about 15 minutes) and that the Grafana viewer account is recreated.
- **To keep outside the NAS.** `compose/.env` (hub serial, myenergi API key, InfluxDB and Grafana
  credentials), in the workstation copy and in the household's password manager.
