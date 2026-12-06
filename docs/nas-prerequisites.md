# Simple NAS setup (Synology Drive sync)

Use a Synology Drive sync task to copy the project from the workstation to the NAS. The project
files live in `repo/`; persistent service data lives alongside that folder, outside the sync
destination.

## Before setup

- Install Synology Container Manager.
- Use the existing NAS admin account for SSH and confirm `sudo docker compose version` works.
- Create a shared folder such as `docker/homeautomation`, included in the Synology backup.
- Network-perimeter security is the household operator's responsibility. Configure the NAS
  firewall and router so the NAS and its services are reachable only from the home network; do
  not create internet-facing port forwards for SSH, Home Assistant, Grafana or InfluxDB. This
  project does not configure or verify those firewall or router rules.
- All Compose services use host networking and bind directly to NAS ports 8123 (Home Assistant),
  3000 (Grafana) and 8086 (InfluxDB); those ports must be available. The services reach InfluxDB
  through `127.0.0.1:8086`. There are no Compose port mappings in host-network mode.
- Set up Synology Drive Server and a workstation sync task that can write to the shared folder.

## Sync the project

Create a one-way sync task from the project folder on the workstation to
`docker/homeautomation/repo/` on the NAS. Adjust `/volume1` if the shared folder is on another
volume. Keep the project's directory structure intact: Compose uses paths relative to its file and
builds the importer from its source directory. Use `repo/` only for the project files; do not set
the sync destination to `docker/homeautomation/`, which also contains persistent service data.

Git-ignored files are not automatically excluded from Synology Drive. Exclude `compose/.env` and
any existing legacy `homeassistant/secrets.yaml` from the sync task; if the task cannot exclude
them, use a sync source that does not contain them. A new `homeassistant/secrets.yaml` is no
longer required. After the initial sync completes, create the NAS-only environment file. Do not
put credentials in the synced source:

```sh
cd /volume1/docker/homeautomation/repo
cp compose/.env.example compose/.env
```

`cd` switches to the synced project root so the following relative paths resolve correctly. Run
the `cp` command only when `compose/.env` does not already exist: `cp` overwrites an existing
destination. Edit the new file on the NAS and enter the required values.

Set `NAS_VOLUME_ROOT` in `compose/.env` to the shared folder path, not the `repo/` subdirectory:

```text
NAS_VOLUME_ROOT=/volume1/docker/homeautomation
```

The stack stores persistent data under that data root in `influxdb/`, `grafana/`, `homeassistant/`
and `importer/`, separate from the synced project files. Restrict access to the environment file:

```sh
sudo chmod 600 /volume1/docker/homeautomation/repo/compose/.env
```

`chmod 600` restricts the environment file to its owner (read and write); other users cannot
read or modify it. Adjust `/volume1` in the command if the shared folder is on another volume.

Create the host-side directories used by the Compose bind mounts before starting the stack:

```sh
mkdir -p /volume1/docker/homeautomation/influxdb/data \
  /volume1/docker/homeautomation/influxdb/config \
  /volume1/docker/homeautomation/grafana/data \
  /volume1/docker/homeautomation/homeassistant \
  /volume1/docker/homeautomation/importer
sudo chown -R 472:0 /volume1/docker/homeautomation/grafana/data
sudo chown -R 10001:10001 /volume1/docker/homeautomation/importer
sudo chmod u+rwx /volume1/docker/homeautomation/grafana/data
sudo chmod u+rwx /volume1/docker/homeautomation/importer
```

Replace the base path with the value of `NAS_VOLUME_ROOT` in `compose/.env`. `mkdir -p` creates
missing directories and leaves existing data untouched; run it again safely if needed.
Grafana runs as UID 472, and the importer runs as UID/GID 10001. The `chown` commands assign those
owners to their data folders; `chmod u+rwx` gives each owner permission to read, write and enter
its directory. These commands affect only the two service data folders.

## Start or update the stack

Over SSH, run:

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml config --quiet
sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml build importer
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml up -d
```

The commands run from the project root:

- `cd` selects that root; Compose resolves its relative paths from the Compose file.
- `config --quiet` validates the Compose file and its environment-variable substitutions without
  printing the resolved configuration. Without `--quiet`, the output may include secret values.
- `build importer` builds the importer image from `../importer`; it does not run the importer.
  `--profile jobs` includes this normally inactive service in the build. Its `network: host`
  build setting lets build steps such as `pip install` use the NAS's network for DNS and PyPI
  access. Separately, all running services use host networking, so service URLs use
  `127.0.0.1` and the Compose `ports:` mappings are unnecessary. This runtime setting is in the
  Compose file; do not add a `--network` flag to the build command.
- `up -d` creates or updates the regular stack services and leaves them running in the background.
  It does not start the importer because that service is restricted to the `jobs` profile.

For an update, let Synology Drive finish syncing the changed project files to `repo/`, then apply
them:

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml config --quiet
sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml build importer
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml up -d
```

The update commands validate the synced Compose configuration, rebuild the importer image, then
apply the stack changes. Rebuilding is needed when importer source, `Dockerfile` or
`pyproject.toml` changes; it can be skipped for updates that only change mounted configuration
such as Home Assistant or Grafana files. After changing `homeassistant/configuration.yaml` or a
package, restart Home Assistant so it reloads those mounted files:

```sh
sudo docker compose --env-file compose/.env -f compose/docker-compose.yml restart homeassistant
```

## Run or schedule importer jobs

The importer is a one-shot Compose job. `up -d` does not start it, and its `restart: "no"` policy
means Docker will not restart it automatically. After the repair command is implemented (task
T051), you can run it manually over SSH whenever needed:

```sh
cd /volume1/docker/homeautomation/repo
sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml run --rm importer repair
```

To run repairs daily, create a **User-defined script** task in DSM **Control Panel → Task
Scheduler → Create → Scheduled Task**. Run it as `root`, choose a daily time, and use the same
command without `sudo`:

```sh
cd /volume1/docker/homeautomation/repo
docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml run --rm importer repair
```

The scheduled invocation and manual command are identical apart from `sudo`. The task runs once
and exits; it does not create a continuously running container. The stack, including InfluxDB,
must be running. Review the Task Scheduler run result if a scheduled run fails.

The initial history backfill is a separate one-time job. The `energy_raw` bucket must have
retention set to **Never** so it can keep the full history. On an existing InfluxDB installation,
open **Data → Buckets**, edit `energy_raw`, select **Never** for retention, and save. The init
script applies this policy automatically when it runs on a new deployment; it does not rerun
automatically on an existing NAS.

Then run the backfill manually:

```sh
sudo docker compose --profile jobs --env-file compose/.env -f compose/docker-compose.yml run --rm importer backfill
```

The default start date is 2021-02-01, based on discovery; use `--start-date YYYY-MM-DD` to
override it. The importer saves its progress under `/data/backfill-progress.json` in the
persistent importer volume. If the cloud rate-limits a run, it exits as partial; run the same
command again later to resume from the saved date. Each run first requests hub status to discover
the Zappi device serial, then makes one history request per day. If a write fails, progress is
saved only after a successful day, so rerunning the same command after fixing the issue retries
that day. The import can take a while; it is not started automatically.

Keep the secret files excluded from sync, and keep persistent data outside the sync destination.
Home Assistant's first-time account and integration setup is described in
[setup-homeassistant.md](setup-homeassistant.md).

## Deployment checklist

- [ ] Container Manager is installed and `sudo docker compose version` works over SSH
- [ ] Synology Drive sync task copies workstation project files to `docker/homeautomation/repo/`
- [ ] `compose/.env` and any legacy `homeassistant/secrets.yaml` are excluded from sync; `.env` is created on the NAS and protected
- [ ] `NAS_VOLUME_ROOT` points to the shared folder included in Synology backup
- [ ] Compose configuration validates and the stack starts
