# Research: Home Energy Data Platform

Items marked *(verify in discovery)* rest on general knowledge of the myenergi cloud API and
must be confirmed by the discovery story before dependent tasks are finalised. Discovery ran on
2026-11-23; R1, R3, R4 and R8 below record what it confirmed or changed, with details in
`docs/discovery/findings.md`.

## R1. Data source and access method

- **Decision**: use the myenergi cloud API through the household's hub serial number and API
  key. Live values come via `ha-myenergi`; per-day history comes via the cloud's history
  endpoints used by the importer. **Confirmed by discovery**: HTTP Digest authentication
  (username = hub serial, password = API key) through `director.myenergi.net`, which names the
  server that holds the hub.
- **Rationale**: the spec fixes the source as the myenergi cloud. The API is the same one
  the vendor app uses and is documented by community projects; access uses the hub serial
  and API key.
- **Alternatives considered**: local device access (rejected: out of scope for this version);
  screen-scraping the app (rejected: fragile and unnecessary).
- **Discovery answers**: no key expiry seen (a new key invalidates the old one); a refused key
  gives HTTP 401 with a Digest challenge. Per-phase values: Harvi generation per phase, live
  only; Zappi grid and internal load per phase live; history has per-phase grid import/export
  (`pect`/`nect`) but generation, EV and consumption only as totals. History resolution is 1
  minute (and hourly), back to about 2021-02, Zappi only: **the Harvi has no history**. Cloud days
  are **UTC** days. No rate limit seen at 1 request per second; the dedicated rate probe has not
  been run (open).

## R2. Live collection path

- **Decision**: Home Assistant + `ha-myenergi` → built-in InfluxDB integration → InfluxDB.
- **Rationale**: constitution Principle VI names both. Configure the InfluxDB connection through
  the Home Assistant UI config entry; keep supported entity filters and measurement options in
  YAML. The integration writes every included entity state change.
- **Live data layout**: the integration writes its native layout (measurement `ha_native`, tag
  `entity_id`). A Flux task normalises it into `myenergi_live` using a committed entity map
  (`influxdb/tasks/entity-map.csv`). The integration's current options are verified at
  implementation time.
- **Alternatives considered**: a bespoke poller (rejected: custom code without need);
  Telegraf (rejected: extra container; no myenergi input plugin).
- **Polling interval**: set from the discovery findings (`docs/discovery/findings.md`), as the
  shortest interval that is safe under the cloud's rate limits (FR-004); not hard-coded.
- **Risk**: `ha-myenergi` is a community integration, not Home Assistant core. Mitigation:
  vendor and pin one reviewed release in the repo; review updates quarterly.

## R3. Canonical series for summaries and solar share

- **Decision (confirmed by discovery, with changes)**: daily and monthly figures and the
  solar share are computed from the cloud's 1-minute history records (importer output), because
  these are energy values per minute and complete after repair. Yearly views are derived from
  the monthly summaries at query time; they are not computed from raw records or persisted
  separately. Changes found:
  history values are **joules per minute** (converted to Wh at import); **house consumption is
  not provided** and is derived as import + generation - export (to be validated in T053); EV energy
  is `h1d + h1b`; history rows are sparse (a missing field means zero, a missing row means no data);
  cloud days are UTC days, so local-time days are built in the Flux tasks (R10). Live Home Assistant
  data is used for the "today, live" view and for health.
- **Rationale**: both live and history paths write the same quantities, but summaries need
  consistent per-slice energy values; minute records from the cloud match the 1-minute slice
  used in FR-010. This also keeps a single code path for backfill and for gap repair.
- **Alternatives considered**: summaries from Home Assistant states only (rejected: not
  recoverable after an outage); merging both sources per query (rejected: complexity, double
  counting risk).
- **Solar share rule (clarification 1)**: per minute, `ev_grid = min(ev, import)`,
  `ev_solar = ev - ev_grid`. If the Zappi and the grid import are read from the same minute
  record, the rule is applied per record.

## R4. Storage design and sizing

- **Decision (confirmed by discovery: the data volume is unchanged, history is one device)**:
  InfluxDB 2.7 line with buckets `energy_raw` (infinite retention), `energy_hourly`,
  `energy_daily`, `energy_monthly` (infinite), and `health` (1 year). Flux tasks downsample.
- Yearly views aggregate the indefinitely retained `energy_monthly` points by local calendar
  year; no `energy_yearly` bucket or scheduled yearly downsampling task is needed.
- **Rationale**: Home Assistant's built-in integration supports InfluxDB 1.x and 2.x; 2.x
  provides buckets with retention and tasks without extra tools (constitution: retention and
  downsampling defined).
- **Sizing**: about 15 fields × 525,600 minutes ≈ 8 million points per device per year before
  compression; typically tens of MB per year on disk. Storage grows over time, so free-space
  monitoring (FR-022) is required.
- **Alternatives considered**: InfluxDB 3 (rejected: unsupported by the built-in integration at
  planning time *(verify)*); Home Assistant recorder only (rejected: poor long-term history).

## R5. Containers, versions, resources

- **Decision**: four services in one Compose project: `homeassistant`, `influxdb`, `grafana`,
  `importer`. All tags pinned to a specific stable version at implementation (exact tags
  recorded in `compose/docker-compose.yml`), none privileged, and memory limits per container.
  All runtime services use host networking so they use the NAS DNS configuration; services
  connect to InfluxDB through `127.0.0.1:8086`, and the Compose `ports:` mappings are omitted.
  Long-running services use restart policy `unless-stopped`; the importer is a one-shot job with
  `restart: "no"`, invoked manually or daily by Synology Task Scheduler.
- **Rationale**: constitution Platform constraints.
- **Alternatives considered**: Home Assistant OS in a VM (rejected: heavier, outside the
  Container Manager rule).

## R6. Persistence, backup, secrets

- **Decision**: bind-mount volumes under one folder on the NAS shared volume (for example
  `/volume1/docker/homeautomation/{homeassistant,influxdb,grafana,importer}`). Secrets are in
  `compose/.env` (ignored by git; the workstation copy is the source of truth); the InfluxDB
  connection entry and its token are stored in Home Assistant's persistent `.storage`.
- **Backup scope (decided 2026-12-11)**: only InfluxDB is backed up, with its own backup command
  (a consistent snapshot) written daily to a separate `backups` shared folder that the household's
  Hyper Backup task copies, with rotation. Everything else is rebuilt from the repository,
  `compose/.env` and the myenergi cloud (`docs/backup.md`). A file-level copy of a running InfluxDB
  can be inconsistent, so the data folders are not part of the backup.

## R7. Read-only guarantee (FR-017)

- **Decision**: the importer only issues read requests; Home Assistant entities that can change
  Zappi settings are disabled in the entity registry and never exposed on dashboards. Grafana
  and InfluxDB have no write path back to the devices.
- **Limitation**: the API key grants full access, so read-only behaviour is enforced by
  design and tests (unit test asserting only GET requests), not by the vendor.

## R8. Gaps and health

- **Decision**: Home Assistant writes these signals to the `health` bucket: a collector
  heartbeat, an internet probe (neutral host), an unauthenticated myenergi cloud reachability
  probe, an API-access sensor (derived from the availability of the `ha-myenergi` entities; the
  cloud answers a refused key with HTTP 401 and a Digest challenge, but how `ha-myenergi`
  presents it is still open and is recorded in T045), and each device's last-seen time. An
  InfluxDB task combines them into `collection_gap` records with a cause:
  - `collector`: the heartbeat is missing;
  - `connection`: the internet probe fails;
  - `cloud`: the internet probe passes but the myenergi cloud is unreachable;
  - `access`: the cloud is reachable but the API key is refused (entities unavailable);
  - `device`: the cloud and access are fine but a device's last-seen time is stale.
  The probe signals are recorded as `ha_native` points (Home Assistant's integration writes to
  one bucket) and read by the tasks through `influxdb/tasks/probe-map.csv`; results are written
  to the `health` bucket.
  Gaps are derived from the live series and these signals, not from the cloud
  minute series; the importer later marks them `repaired` when cloud minute data fills the period.
  Storage free space (FR-022) is read with Home Assistant's built-in
  `systemmonitor` integration from a read-only mount of the NAS data volume and written to the
  `health` bucket (warning below 15% free, configurable); no custom code.
- **Rationale**: matches FR-007, FR-008, FR-011, FR-012 without extra tools. Two configurable
  thresholds apply: 5 minutes for probe-based causes (`collector`, `connection`, `cloud`,
  `access`) and 15 minutes for a device's data silence (`device`), with a night exception for
  solar fields. The gap-detection and health-status tasks run every minute, so a probe-based
  outage is flagged in about 6 to 7 minutes.
- **Alternatives considered**: external uptime monitor (rejected: out of scope for phone
  alerts and adds a service).

## R9. Dashboards, access, export

- **Decision**: Grafana provisioned from repo files; anonymous access disabled; a shared read-only Viewer account for the
  household (clarification 3) and a separate admin login; exports through Grafana's CSV download of
  panels/Explore plus a documented parameterised Flux query for custom ranges
  (contracts/export-format.md).
- **Alternatives considered**: a custom export UI (rejected: custom code, YAGNI).

## R10. Time zone and daylight saving

- **Decision**: store timestamps in UTC; define days and months in the household's local time
  zone in Flux tasks and dashboards; test the two daylight-saving transition days.
