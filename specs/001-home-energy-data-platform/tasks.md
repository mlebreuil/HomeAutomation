---

description: "Task list for the Home Energy Data Platform"
---

# Tasks: Home Energy Data Platform

**Input**: Design documents from `/specs/001-home-energy-data-platform/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included for the custom importer, the solar-share and gap queries, and configuration
validation, because constitution Principle IV requires tests or validation for non-trivial logic.

**Organization**: Tasks are grouped by user story. Stories are numbered as in the spec
(US1 discovery, US2 live and daily view, US3 monthly/yearly and solar share, US4 gaps and
health, US5 backfill, US6 query and export). Phases run in dependency order: US1, US2, US4,
US5, US3, US6, because US3 reads the per-minute data written by the importer (US5).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story the task belongs to
- Paths are relative to the repository root. Field constraints are defined in
  `specs/001-home-energy-data-platform/data-model.md` (cited as `data-model.md Entity.field`).

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Repository skeleton and tooling

- [X] T001 Create the folder structure from plan.md (`compose/`, `homeassistant/`, `influxdb/init/`, `influxdb/tasks/`, `grafana/provisioning/datasources/`, `grafana/provisioning/dashboards/`, `grafana/dashboards/`, `importer/src/myenergi_importer/`, `importer/tests/unit/`, `importer/tests/integration/`, `importer/tests/fixtures/`, `docs/discovery/samples/`) with a `.gitkeep` where empty
- [X] T002 Create `compose/.env.example` listing variable names only (hub serial, API key, InfluxDB admin user/password/token names, per-consumer tokens (including the `tasks` token), Grafana admin password, Grafana viewer password, Home Assistant API token for the setup script, time zone, NAS volume root) with no values
- [X] T003 [P] Verify `.gitignore` excludes `compose/.env`, any legacy `homeassistant/secrets.yaml`, and the raw samples folder; keep Home Assistant integration credentials out of the repository
- [X] T004 [P] Initialise the Python 3.12 project in `importer/pyproject.toml` with dependencies `httpx`, `influxdb-client`, `pydantic` and dev dependencies `pytest`, `respx`, `ruff`
- [X] T005 [P] Add `.yamllint` config at the repository root and `scripts/check.sh` running `yamllint`, `ruff`, `pytest` and `docker compose config`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Stack that every story needs. No story work before this is complete. Schema-dependent importer code is deferred to the post-discovery foundation.

- [X] T006 Write `compose/docker-compose.yml` with services `influxdb`, `grafana`, `homeassistant` and an `importer` job: pinned stable image tags (choose the latest stable tag of each image at implementation time, pin it, and record the tags and the date chosen in `compose/VERSIONS.md`; the vendored `ha-myenergi` version is recorded in its own `VERSION.md`), host networking for runtime services, `restart: unless-stopped` for long-running services and `restart: "no"` for the one-shot importer, memory limits, no `privileged`, bind mounts under the NAS volume root (research.md R5, R6), env from `compose/.env`
- [X] T007 [P] Write `influxdb/init/setup-buckets.sh` creating/updating buckets `energy_raw` (infinite), `energy_hourly`, `energy_daily`, `energy_monthly` (infinite) and `health` (1 year) per `contracts/influxdb-schema.md`, and per-consumer scoped tokens (Home Assistant and importer write; Grafana read; a `tasks` token for the Flux tasks, see contracts/influxdb-schema.md)
- [X] T008 [P] Write `grafana/provisioning/datasources/influxdb.yaml` pointing at `127.0.0.1:8086` (Flux; host networking) using the Grafana read token from environment
- [X] T009 [P] Write `grafana/provisioning/dashboards/dashboards.yaml` provider loading `grafana/dashboards/`, disable anonymous access in the Grafana service environment in `compose/docker-compose.yml`, and provision a read-only Viewer account whose password comes from `compose/.env` (FR-021)
- [X] T010 Write `homeassistant/configuration.yaml` with the InfluxDB YAML options (entity filter and `override_measurement`) and recorder defaults; configure the InfluxDB 2.x connection through the Home Assistant UI config entry
- [X] T011 [P] Write config loading in `importer/src/myenergi_importer/config.py` reading settings and secrets from environment only
- [X] T012 Write `importer/Dockerfile` (pinned Python base tag, non-root user) and wire it into `compose/docker-compose.yml` as a host-networked one-shot job with `restart: "no"`; CLI subcommands implemented by T050/T051 are invoked with `docker compose run`, manually or through an external scheduler
- [X] T013 Verify the foundation: run `docker compose -f compose/docker-compose.yml config` and `scripts/check.sh`; fix any failure

**Checkpoint**: stack definition validates; discovery (US1) can begin.

---

## Phase 3: User Story 1 - Discover what the myenergi cloud provides (Priority: P1) 🎯 MVP

**Goal**: Documented, evidence-backed findings about what the myenergi cloud offers.

**Independent Test**: `docs/discovery/findings.md` covers every item in
`contracts/discovery-findings-template.md` with anonymised samples and no credentials.

### Tests for User Story 1

- [X] T014 [P] [US1] Unit test that the discovery client sends only GET requests in `importer/tests/unit/test_readonly.py` (FR-017)
- [X] T015 [P] [US1] Unit test for the anonymiser (timestamps shifted, serials and identifiers removed, no credential strings) in `importer/tests/unit/test_anonymise.py` (FR-002)

### Implementation for User Story 1

- [X] T016 [US1] Implement the myenergi cloud client (authentication, hub discovery, GET-only) in `importer/src/myenergi_importer/client.py`
- [X] T017 [US1] Implement the anonymiser in `importer/src/myenergi_importer/anonymise.py`
- [X] T018 [US1] Implement the discovery command in `importer/src/myenergi_importer/discovery.py`: list measurements, phases, resolution, history depth, refresh behaviour and rate-limit behaviour, and how an invalid or expired API key is reported (by the cloud and by `ha-myenergi`), writing raw samples outside the repository and anonymised excerpts to `docs/discovery/samples/`
- [X] T019 [US1] Run discovery against the household's account (follow quickstart.md step 1) and collect raw output
- [X] T020 [US1] Write `docs/discovery/findings.md` following `contracts/discovery-findings-template.md`, including whether solar generation, grid import/export and EV energy are exposed and how an invalid or expired API key is reported
- [X] T021 [US1] Update `research.md` R1, R3, R4 and R8 and `data-model.md` to reflect the findings; confirm or change the `Measurement.quantity`, `Measurement.phase` and `Measurement.resolution` values and units before the post-discovery foundation is implemented; list any spec assumption that proved wrong in `docs/discovery/findings.md`
- [X] T022 [US1] Run `git grep` for the API key and hub serial in the repository and confirm no matches (SC-009)

**Checkpoint**: facts known; later tasks can be adjusted before building collection.

---

## Phase 4: Post-Discovery Foundation (Blocking Prerequisites)

**Purpose**: Importer models, device registry and writer, built after discovery so they use the real measurements, phases, units and resolutions. No story after US1 can start before this is complete.

- [X] T023 Define shared importer models in `importer/src/myenergi_importer/models.py` using pydantic for `Measurement` per data-model.md (`Measurement.quantity`, `Measurement.phase`, `Measurement.source`, `Measurement.resolution` allowed values; missing values never written as zero)
- [X] T024 Define the Device registry in `importer/src/myenergi_importer/devices.py` and write `Device` records to `health` per data-model.md Device.device, Device.type, Device.phases (1 or 3), Device.last_seen and Device.status
- [X] T025 [P] Write the InfluxDB writer in `importer/src/myenergi_importer/influx.py` writing to `energy_raw` and `health` with the identity (`Measurement` tags + timestamp) so rewrites overwrite (data-model.md Measurement identity)

**Checkpoint**: models and writer match the discovery findings; stories can begin.

---

## Phase 5: User Story 2 - See live and daily energy flows (Priority: P1)

**Goal**: Live collection and a daily view for the Zappi and the Harvi.

**Independent Test**: after startup, the "Live & daily" dashboard shows grid import/export,
consumption, EV charging and solar production for both devices.

### Implementation for User Story 2

- [X] T026 [US2] Vendor the pinned `ha-myenergi` release into `homeassistant/custom_components/myenergi/` and record the version and source in `homeassistant/custom_components/myenergi/VERSION.md`
- [X] T027 [US2] Write `homeassistant/setup/setup_myenergi.py` that creates the `myenergi` config entry through Home Assistant's API (credentials from environment, never printed) and applies `homeassistant/setup/entity-policy.yaml`; write `entity-policy.yaml` listing the polling interval and the control entities to disable; the polling interval MUST be the shortest interval that discovery (`docs/discovery/findings.md`) found safe under the cloud's rate limits (FR-004), falling back to the integration's default if discovery finds no limit information (research.md R7); document usage in `docs/nas-setup.md`, including the one-time bootstrap: create the Home Assistant owner account, create a long-lived access token from the profile page (Security tab), and put it in `compose/.env` as the Home Assistant API token (gitignored, T003)
- [X] T028 [US2] Write `homeassistant/setup/verify_entity_policy.py` that reads Home Assistant's entity registry through the API and fails if any control entity listed in `homeassistant/setup/entity-policy.yaml` is enabled (FR-017)
- [X] T029 [P] [US2] Write `homeassistant/packages/myenergi.yaml` with serial-free helper sensors for site totals and per-phase myenergi measurements, deriving house consumption from import + generation - export
- [X] T030 [P] [US2] Configure the InfluxDB integration include list in `homeassistant/configuration.yaml` to write only serial-free `sensor.myenergi_helper_*` and health-probe entities as `ha_native`; do not include raw integration entities whose IDs or values expose serial numbers
- [X] T031 [US2] Start the stack on the NAS, configure the InfluxDB 2.x UI entry and apply the YAML entity filter, then run `homeassistant/setup/setup_myenergi.py` and confirm `ha_native` points arrive in `energy_raw` (quickstart.md step 2)
- [X] T032 [US2] Write `influxdb/tasks/entity-map.csv` listing only serial-free helper entity IDs from `homeassistant/packages/myenergi.yaml`, with device, `Measurement.quantity` and `Measurement.phase` (data-model.md Measurement.quantity, Measurement.phase); never store raw integration entity IDs containing serials
- [X] T033 [US2] Write the Flux task `influxdb/tasks/normalise-live.flux` (runs every minute) that maps `ha_native` points through `entity-map.csv` into `myenergi_live` with `Measurement.source` = `live`, `Measurement.resolution` = `live` and field `power_w` (data-model.md Measurement.source, Measurement.resolution), a test in `influxdb/tasks/tests/normalise_live_test.flux`, and create `influxdb/init/setup-tasks.sh` rendering the CSV map and registering this task with the tasks token
- [X] T034 [US2] Build the dashboard "Live & daily" in `grafana/dashboards/live-daily.json` with panels for production, grid import/export, consumption and EV power, per phase and total, units shown, local time zone
- [X] T035 [US2] Verify the "Live & daily" dashboard shows both devices (quickstart.md step 3, SC-002)

**Checkpoint**: live data visible; collection is running (needed for US4 history of gaps).

---

## Phase 6: User Story 4 - Trust the data: gaps and device health (Priority: P2)

**Goal**: Gaps visible with a cause, and a health view.

**Independent Test**: block internet access for a short period; the health view flags it and
the history shows a gap, not zero.

*(Placed before US5 and US3 because gap detection must run as early as possible to explain the first week of data.)*

### Tests for User Story 4

- [X] T036 [P] [US4] Flux test for gap detection (distinguishes the causes `collector`, `connection`, `cloud`, `access` and `device` from the probe signals; night is not a gap for generation; probe-based causes are flagged after 5 minutes, device silence after 15 minutes) in `influxdb/tasks/tests/gap_detection_test.flux`

### Implementation for User Story 4

- [X] T037 [P] [US4] Add health probes in `homeassistant/packages/health.yaml`, recorded as `ha_native` points through the InfluxDB integration (T030), with their entity IDs and components listed in `influxdb/tasks/probe-map.csv`: collector heartbeat, internet reachability (neutral host), myenergi cloud reachability (unauthenticated), and an API-access sensor (template binary sensor derived from the availability of the `ha-myenergi` entities; failure mode as recorded by discovery)
- [X] T038 [US4] Write the Flux task `influxdb/tasks/gap-detection.flux` producing `collection_gap` records with `cause` (data-model.md Collection Gap.cause) and `state` (data-model.md Collection Gap.state) from the live series and the health signals (collector heartbeat, internet probe, cloud reachability, API-access sensor, device last-seen), reading the probe signals from `ha_native` through `influxdb/tasks/probe-map.csv` using the cause rules in research.md R8, not from the cloud minute series, scheduled every minute, using the two configurable thresholds (5 minutes for probe-based causes, 15 minutes for device silence; research.md R8) and a night exception for solar fields, and append it to `influxdb/init/setup-tasks.sh` to register it in InfluxDB with the `tasks` token
- [X] T039 [US4] Write the Flux task `influxdb/tasks/health-status.flux` producing `health_status` per component (data-model.md Health Status.state, Device.status), reading the probe signals from `ha_native` through `influxdb/tasks/probe-map.csv`, scheduled every minute and using the same two thresholds as gap detection, and append it to `influxdb/init/setup-tasks.sh` to register it in InfluxDB with the `tasks` token
- [X] T040 [US4] Mount the NAS data volume read-only in the `homeassistant` service in `compose/docker-compose.yml`, configure `systemmonitor` for that path in `homeassistant/packages/health.yaml` (recorded as `ha_native`, added to `influxdb/tasks/probe-map.csv` with component `storage`), add a `storage` component to `influxdb/tasks/health-status.flux` (data-model.md Health Status.component) (FR-022)
- [X] T041 [US4] As a secondary source, detect refused-access responses in the importer client and write them to `health` in `importer/src/myenergi_importer/client.py` and `importer/src/myenergi_importer/influx.py` (cause `access`)
- [X] T042 [US4] Build the dashboard "Health & gaps" in `grafana/dashboards/health-gaps.json` showing current state, last reported times, a free-space panel with the 15% warning threshold (FR-022, SC-011), gap list with causes (repaired gaps shown distinctly, with their cause), and the gap rendered as gaps (not zero) in time series
- [X] T043 [US4] Set the Grafana time-series panels in `grafana/dashboards/live-daily.json` so missing data is shown as a gap (no null-as-zero) (FR-007)
- [ ] T044 [US4] Verify (first confirm with `influx task list` that the normalisation, gap-detection and health-status tasks are registered) by blocking the NAS internet access for 20 minutes: gap appears with cause `connection` and the health view flags it within 10 minutes (SC-005)
- [ ] T045 [US4] Verify access-loss detection (SC-005): temporarily set a wrong API key for the integration, confirm the health view shows `access_problem` within 10 minutes and the gap has cause `access` (data-model.md Collection Gap.cause), then restore the key

**Checkpoint**: gaps and health trustworthy.

---

## Phase 7: User Story 5 - Import history from the cloud (Priority: P3)

**Goal**: History before go-live, and gap repair after outages.

**Independent Test**: on an empty history, the import fills dates before go-live; rerunning
does not change point counts; totals match the vendor app within 2%.

### Tests for User Story 5

- [X] T046 [P] [US5] Unit test for parsing recorded cloud day records into measurements in `importer/tests/unit/test_parse_history.py` using fixtures in `importer/tests/fixtures/`
- [X] T047 [P] [US5] Unit test for rate-limit handling and resumable progress in `importer/tests/unit/test_ratelimit.py` (FR-013)
- [X] T048 [P] [US5] Integration test for idempotent import (run twice, same point count) against a throwaway InfluxDB in `importer/tests/integration/test_idempotent.py`

### Implementation for User Story 5

- [X] T049 [US5] Implement the history parser in `importer/src/myenergi_importer/history.py` mapping cloud fields to `Measurement` (`Measurement.quantity`, `Measurement.phase`, `Measurement.source` = `cloud`) with unit conversion found in discovery, and set `Measurement.resolution` (data-model.md Measurement.resolution) for each record
- [X] T050 [US5] Implement the `backfill` CLI subcommand, exposed through `python -m myenergi_importer`, in `importer/src/myenergi_importer/backfill.py`; iterate days from the earliest available date, respect rate limits, resume progress, and write a `backfill_run` record (data-model.md Backfill Run.kind, Backfill Run.outcome, Backfill Run.range_start, Backfill Run.range_end, Backfill Run.points_written and Backfill Run.earliest_available); support manual invocation as `docker compose run --rm importer backfill`
- [X] T051 [US5] Implement the `repair` CLI subcommand, exposed through `python -m myenergi_importer`, in `importer/src/myenergi_importer/repair.py`; re-read the last 7 days (configurable) and fill gaps, setting matching `Collection Gap.state` to `repaired` (data-model.md Collection Gap.state) only if cloud minute data exists for the entire gap period; support manual invocation and daily scheduling through Synology Task Scheduler using `docker compose run --rm importer repair`, and document both in `docs/nas-setup.md`
- [X] T052 [US5] Test outage repair (SC-010): stop the collector for about 2 hours, run `docker compose run --rm importer repair`, and verify the gap is marked `repaired` (data-model.md Collection Gap.state) and the per-minute data for the period is complete; record the result in `docs/validation-results.md`; the full one-day case is confirmed in final validation
- [X] T053 [US5] Run the initial backfill, compare monthly totals with the myenergi app (within 2%, SC-007) and rerun to confirm no duplicates

**Checkpoint**: full history available; outages repairable (SC-010).

---

## Phase 8: User Story 3 - Self-consumption and solar-powered EV charging (Priority: P2)

**Goal**: Monthly and yearly summaries and the solar share of EV charging.

**Independent Test**: after the importer has loaded a month of data, the monthly dashboard shows the solar-powered share
of EV charging and the self-consumption rate without manual calculation.

### Tests for User Story 3

- [X] T054 [P] [US3] Flux test for the solar-share rule (`ev_grid = min(ev, import)` per minute; no grid import is 100% solar) in `influxdb/tasks/tests/solar_share_test.flux`
- [X] T055 [P] [US3] Flux test for daylight-saving days (spring and autumn transitions keep correct daily totals) in `influxdb/tasks/tests/dst_test.flux` (FR-020)
- [X] T072 [US3] Add a Flux test in `influxdb/tasks/tests/yearly_summary_test.flux` using a complete local calendar year (including a leap-year case) to verify energy totals equal the sums of its `energy_monthly` records, ratios are recomputed from annual totals rather than averaged from monthly ratios, and yearly coverage is weighted by each month's actual duration
- [X] T073 [US3] Build the dashboard "Daily energy" in `grafana/dashboards/daily-energy.json` (generated by `scripts/build-dashboards.py`) with the energy per local day in kWh from `energy_daily`: production, consumption, import, export, EV solar and grid, self-consumption rate, solar-powered EV share, coverage and a downloadable table, plus the energy so far today integrated from the live power; link it from "Live & daily" (FR-009, FR-020, SC-006)

### Implementation for User Story 3

- [X] T056 [US3] Write the Flux task `influxdb/tasks/downsample-hourly.flux` computing hourly summaries into `energy_hourly` with every field of data-model.md Energy Flow Summary (Energy Flow Summary.production_wh, Energy Flow Summary.consumption_wh, Energy Flow Summary.import_wh, Energy Flow Summary.export_wh, Energy Flow Summary.ev_wh, Energy Flow Summary.ev_solar_wh, Energy Flow Summary.ev_grid_wh, Energy Flow Summary.self_consumption_ratio, Energy Flow Summary.ev_solar_ratio and Energy Flow Summary.coverage), computed from the per-minute records
- [X] T057 [US3] Write the Flux task `influxdb/tasks/downsample-daily.flux` for local-time days into `energy_daily` per data-model.md Energy Flow Summary.self_consumption_ratio, Energy Flow Summary.ev_solar_wh, Energy Flow Summary.ev_grid_wh and Energy Flow Summary.ev_solar_ratio
- [X] T058 [P] [US3] Write the Flux task `influxdb/tasks/downsample-monthly.flux` for local-time months into `energy_monthly`, computing the ratios from the summed energies of the month (production, export, EV energy and EV solar energy), never by averaging daily ratios (data-model.md Energy Flow Summary.self_consumption_ratio, Energy Flow Summary.ev_solar_ratio)
- [X] T059 [US3] Build the dashboard "Monthly & yearly" in `grafana/dashboards/monthly-yearly.json` with production, consumption, import, export, self-consumption rate, EV energy and solar-powered EV share (amount and percentage); derive yearly views from `energy_monthly`, summing additive fields and recomputing ratios from annual totals, and state the calculation basis (FR-009, FR-010, SC-006)
- [X] T060 [US3] Append the hourly, daily and monthly summary tasks to `influxdb/init/setup-tasks.sh` (created by the normalisation task), register them in InfluxDB and run them against existing data; yearly views are query-time aggregations and do not require a registered task
- [X] T061 [US3] Mark imported coarser history distinguishably through `Measurement.resolution` (data-model.md Measurement.resolution) and show the earliest available date (data-model.md Backfill Run.earliest_available) on the "Monthly & yearly" dashboard in `grafana/dashboards/monthly-yearly.json`
- [X] T062 [US3] Verify: read the solar-powered share for the last full month in under one minute (SC-004)

**Checkpoint**: core analysis answers are available.

---

## Phase 9: User Story 6 - Query and export history (Priority: P3)

**Goal**: Custom queries and CSV export for what-if analysis.

**Independent Test**: export one year of daily data and open it correctly in a spreadsheet.

- [X] T063 [P] [US6] Build the dashboard "Explore & export" in `grafana/dashboards/explore-export.json` with variables for date range, quantities and resolution (minute, hour, day, month)
- [X] T064 [P] [US6] Write the parameterised export Flux query in `influxdb/tasks/export-query.flux` producing the columns defined in `contracts/export-format.md` (missing values as empty, never zero)
- [X] T065 [US6] Document how to export and run what-if analysis (for example adding a battery) in `docs/export-and-analysis.md`
- [X] T066 [US6] Verify: export one year of daily data in under one minute and open it in a spreadsheet (SC-008)

---

## Phase 10: Polish & Cross-Cutting Concerns

- [X] T067 [P] Add a Flux/compose-level check in `scripts/check.sh` that retention matches the plan (infinite raw and monthly summaries), and that no `energy_yearly` bucket is configured (FR-006)
- [ ] T068 [P] Document the backup in `docs/backup.md` (a scheduled InfluxDB backup command writing to the `backups` shared folder, which a Hyper Backup task copies; only InfluxDB is backed up, decision of 2026-12-11), then test restore: restore an InfluxDB backup into a throwaway container, compare point counts for `energy_raw` with the source, confirm the Hyper Backup task lists the `backups` shared folder, and record the result in `docs/backup.md` (FR-019, research.md R6)
- [X] T069 [P] Document the device inventory and automation intent (constitution Development Workflow) in `docs/inventory.md`, including a quarterly review of the vendored `ha-myenergi` release, the pinned image tags and device firmware (constitution Security; research.md R2)
- [ ] T070 Run the full quickstart validation (`specs/001-home-energy-data-platform/quickstart.md`), including checking yearly totals and ratios against the contributing monthly summaries, and record the results of SC-001 to SC-011 in `docs/validation-results.md`
- [ ] T071 Review the plan's Complexity Tracking items (setup script for the integration, custom importer) and record the household's acceptance in `docs/decisions.md`

---

## Dependencies & Execution Order

- Setup (Phase 1) → Foundational (Phase 2) → US1 → post-discovery foundation → other stories.
- **US1 (discovery)** runs right after the foundation: its findings may change tasks in the post-discovery foundation and US2 to US6 (the task that updates the design documents records this). Re-check this file after it.
- The **post-discovery foundation** (models, device registry, writer) must finish before US2, US4, US5 and US3.
- **US2** needs the foundation; **US4** needs US2 data; **US5** needs US1's client and the foundation; **US3 requires US5** (summaries and the solar share read the per-minute cloud data, which only the importer writes); **US6** needs data from US2 or US5.
- Within US3, T072 validates yearly aggregation from the monthly summaries and must be completed before implementing the yearly dashboard in T059.
- Execution order: Setup → Foundational → US1 → Post-discovery foundation → US2 → US4 → US5 → US3 → US6.
- Within a story: tests → implementation → verification.

## Parallel Opportunities

- Setup: T003, T004, T005 together.
- Foundational: T007, T008, T009 and T011 together. Post-discovery foundation: the writer (T025) can start once the models (T023) exist.
- US1: T014 and T015 together. US3: T054, T055, T058, T072. US5: T046, T047, T048. US6: T063, T064.
- After the post-discovery foundation (T025), US2 (T026 to T035) and US5 code (T046 to T051) can proceed in parallel by different people or sessions.

## Implementation Strategy

- **MVP**: Setup, Foundational and US1 (discovery) deliver the first verified facts. The first usable
  increment is MVP + US2 (live dashboard).
- **Incremental delivery**: add US4 (trust), then US3 (answers), then US5 (history), then US6.
- Stop after each checkpoint and validate with the matching quickstart step.
