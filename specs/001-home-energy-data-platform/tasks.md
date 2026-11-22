---

description: "Task list for the Home Energy Data Platform"
---

# Tasks: Home Energy Data Platform

**Input**: Design documents from `/specs/001-home-energy-data-platform/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included for the custom importer, the solar-share and gap queries, and configuration
validation, because constitution Principle IV requires tests or validation for non-trivial logic.

**Organization**: Tasks are grouped by user story. Story order follows spec priorities: US1
(discovery, P1), US2 (live and daily view, P1), US3 (monthly/yearly and solar share, P2), US4
(gaps and health, P2), US5 (backfill, P3), US6 (query and export, P3).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story the task belongs to
- Paths are relative to the repository root. Field constraints are defined in
  `specs/001-home-energy-data-platform/data-model.md` (cited as `data-model.md Entity.field`).

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Repository skeleton and tooling

- [ ] T001 Create the folder structure from plan.md (`compose/`, `homeassistant/`, `influxdb/init/`, `influxdb/tasks/`, `grafana/provisioning/datasources/`, `grafana/provisioning/dashboards/`, `grafana/dashboards/`, `importer/src/myenergi_importer/`, `importer/tests/unit/`, `importer/tests/integration/`, `importer/tests/fixtures/`, `docs/discovery/samples/`) with a `.gitkeep` where empty
- [ ] T002 Create `compose/.env.example` listing variable names only (hub serial, API key, InfluxDB admin user/password/token names, per-consumer tokens, Grafana admin password, time zone, NAS volume root) with no values
- [ ] T003 [P] Create `homeassistant/secrets.yaml.example` listing secret names only, and verify `.gitignore` excludes `compose/.env`, `homeassistant/secrets.yaml` and raw samples folder
- [ ] T004 [P] Initialise the Python 3.12 project in `importer/pyproject.toml` with dependencies `httpx`, `influxdb-client`, `pydantic` and dev dependencies `pytest`, `respx`, `ruff`
- [ ] T005 [P] Add `.yamllint` config at the repository root and a `Makefile` (or `scripts/check.sh`) running `yamllint`, `ruff`, `pytest` and `docker compose config`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Stack that every story needs. No story work before this is complete.

- [ ] T006 Write `compose/docker-compose.yml` with services `influxdb`, `grafana`, `homeassistant` and an `importer` job: pinned stable image tags, `restart: unless-stopped`, memory limits, no `privileged`, bind mounts under the NAS volume root (research.md R5, R6), env from `compose/.env`
- [ ] T007 [P] Write `influxdb/init/setup-buckets.sh` creating buckets `energy_raw` (2 years), `energy_hourly`, `energy_daily`, `energy_monthly` (infinite) and `health` (1 year) per `contracts/influxdb-schema.md`, and per-consumer scoped tokens (Home Assistant and importer write; Grafana read)
- [ ] T008 [P] Write `grafana/provisioning/datasources/influxdb.yaml` pointing at InfluxDB (Flux) using the Grafana read token from environment
- [ ] T009 [P] Write `grafana/provisioning/dashboards/dashboards.yaml` provider loading `grafana/dashboards/`, and set anonymous Viewer role and admin login in the Grafana service environment in `compose/docker-compose.yml` (clarification 3, FR-021)
- [ ] T010 Write `homeassistant/configuration.yaml` with the `influxdb:` block (InfluxDB 2.x, token from `!secret`, bucket `energy_raw`) and recorder defaults
- [ ] T011 Define shared importer models in `importer/src/myenergi_importer/models.py` using pydantic for `Measurement` per data-model.md (`Measurement.quantity`, `Measurement.phase`, `Measurement.source` allowed values; missing values never written as zero)
- [ ] T012 [P] Write the InfluxDB writer in `importer/src/myenergi_importer/influx.py` writing to `energy_raw` and `health` with the identity (`Measurement` tags + timestamp) so rewrites overwrite (data-model.md Measurement identity)
- [ ] T013 [P] Write config loading in `importer/src/myenergi_importer/config.py` reading settings and secrets from environment only
- [ ] T014 Write `importer/Dockerfile` (pinned Python base tag, non-root user) and wire it into `compose/docker-compose.yml` as a one-shot/scheduled service
- [ ] T015 Verify the foundation: run `docker compose -f compose/docker-compose.yml config` and `scripts/check.sh`; fix any failure

**Checkpoint**: stack definition validates; user stories can begin.

---

## Phase 3: User Story 1 - Discover what the myenergi cloud provides (Priority: P1) 🎯 MVP

**Goal**: Documented, evidence-backed findings about what the myenergi cloud offers.

**Independent Test**: `docs/discovery/findings.md` covers every item in
`contracts/discovery-findings-template.md` with anonymised samples and no credentials.

### Tests for User Story 1

- [ ] T016 [P] [US1] Unit test that the discovery client sends only GET requests in `importer/tests/unit/test_readonly.py` (FR-017)
- [ ] T017 [P] [US1] Unit test for the anonymiser (timestamps shifted, serials and identifiers removed, no credential strings) in `importer/tests/unit/test_anonymise.py` (FR-002)

### Implementation for User Story 1

- [ ] T018 [US1] Implement the myenergi cloud client (authentication, hub discovery, GET-only) in `importer/src/myenergi_importer/client.py`
- [ ] T019 [US1] Implement the anonymiser in `importer/src/myenergi_importer/anonymise.py`
- [ ] T020 [US1] Implement the discovery command in `importer/src/myenergi_importer/discovery.py`: list measurements, phases, resolution, history depth, refresh behaviour and rate-limit behaviour, writing raw samples outside the repository and anonymised excerpts to `docs/discovery/samples/`
- [ ] T021 [US1] Run discovery against the household's account (follow quickstart.md step 1) and collect raw output
- [ ] T022 [US1] Write `docs/discovery/findings.md` following `contracts/discovery-findings-template.md`, including whether solar generation, grid import/export and EV energy are exposed
- [ ] T023 [US1] Update `research.md` R1, R3, R4 and R8 and `data-model.md` to reflect the findings; list any spec assumption that proved wrong in `docs/discovery/findings.md`
- [ ] T024 [US1] Run `git grep` for the API key and hub serial in the repository and confirm no matches (SC-009)

**Checkpoint**: facts known; later tasks can be adjusted before building collection.

---

## Phase 4: User Story 2 - See live and daily energy flows (Priority: P1)

**Goal**: Live collection and a daily view for the Zappi and the Harvi.

**Independent Test**: after startup, the "Live & daily" dashboard shows grid import/export,
consumption, EV charging and solar production for both devices.

### Implementation for User Story 2

- [ ] T025 [US2] Vendor the pinned `ha-myenergi` release into `homeassistant/custom_components/myenergi/` and record the version and source in `homeassistant/custom_components/myenergi/VERSION.md`
- [ ] T026 [US2] Document the one-time UI setup of the integration (add integration, disable control entities per research.md R7) in `docs/setup-homeassistant.md`
- [ ] T027 [P] [US2] Write `homeassistant/packages/myenergi.yaml` with helper sensors and entity naming that maps to `Measurement.quantity` and `Measurement.phase` per data-model.md
- [ ] T028 [P] [US2] Configure the InfluxDB integration include/exclude lists in `homeassistant/configuration.yaml` so only myenergi entities are written, tagged with `source` = `live`
- [ ] T029 [US2] Build the dashboard "Live & daily" in `grafana/dashboards/live-daily.json` with panels for production, grid import/export, consumption and EV power, per phase and total, units shown, local time zone
- [ ] T030 [US2] Start the stack on the NAS, add the integration, and verify points arrive in `energy_raw` and the dashboard shows both devices (quickstart.md steps 2 and 3, SC-002)

**Checkpoint**: live data visible; collection is running (needed for US4 history of gaps).

---

## Phase 5: User Story 4 - Trust the data: gaps and device health (Priority: P2)

**Goal**: Gaps visible with a cause, and a health view.

**Independent Test**: block internet access for a short period; the health view flags it and
the history shows a gap, not zero.

*(Placed before US3 because gap detection must run as early as possible to explain the first week of data.)*

### Tests for User Story 4

- [ ] T031 [P] [US4] Flux test for gap detection (outage causes `collector`, `connection`, `cloud`, `access`, `device`; night is not a gap for generation) in `influxdb/tasks/tests/gap_detection_test.flux`

### Implementation for User Story 4

- [ ] T032 [P] [US4] Add heartbeat and cloud reachability sensors in `homeassistant/packages/health.yaml` writing to the `health` bucket
- [ ] T033 [US4] Write the Flux task `influxdb/tasks/gap-detection.flux` producing `collection_gap` records with `cause` (data-model.md Collection Gap.cause) using the configurable silence threshold (default 15 minutes) and a night exception for solar fields
- [ ] T034 [US4] Write the Flux task `influxdb/tasks/health-status.flux` producing `health_status` per component (data-model.md Health Status.state, Device.status)
- [ ] T035 [US4] Detect access problems in the importer client and write them to `health` in `importer/src/myenergi_importer/client.py` and `importer/src/myenergi_importer/influx.py` (cause `access`)
- [ ] T036 [US4] Build the dashboard "Health & gaps" in `grafana/dashboards/health-gaps.json` showing current state, last reported times, gap list with causes, and the gap rendered as gaps (not zero) in time series
- [ ] T037 [US4] Set the Grafana time-series panels in `grafana/dashboards/live-daily.json` so missing data is shown as a gap (no null-as-zero) (FR-007)
- [ ] T038 [US4] Verify by blocking the NAS internet access for 20 minutes: gap appears with cause, health flags within 15 minutes (SC-005)

**Checkpoint**: gaps and health trustworthy.

---

## Phase 6: User Story 3 - Self-consumption and solar-powered EV charging (Priority: P2)

**Goal**: Monthly and yearly summaries and the solar share of EV charging.

**Independent Test**: from a month of data, the monthly dashboard shows the solar-powered share
of EV charging and the self-consumption rate without manual calculation.

### Tests for User Story 3

- [ ] T039 [P] [US3] Flux test for the solar-share rule (`ev_grid = min(ev, import)` per minute; no grid import is 100% solar) in `influxdb/tasks/tests/solar_share_test.flux`
- [ ] T040 [P] [US3] Flux test for daylight-saving days (spring and autumn transitions keep correct daily totals) in `influxdb/tasks/tests/dst_test.flux` (FR-020)

### Implementation for User Story 3

- [ ] T041 [US3] Write the Flux task `influxdb/tasks/downsample-hourly.flux` computing hourly summaries into `energy_hourly` per data-model.md Energy Flow Summary (including `coverage`)
- [ ] T042 [US3] Write the Flux task `influxdb/tasks/downsample-daily.flux` for local-time days into `energy_daily` (including `self_consumption_ratio`, `ev_solar_wh`, `ev_grid_wh`, `ev_solar_ratio` per data-model.md Energy Flow Summary)
- [ ] T043 [P] [US3] Write the Flux task `influxdb/tasks/downsample-monthly.flux` for local-time months into `energy_monthly`
- [ ] T044 [P] [US3] Write the Flux task `influxdb/tasks/charging-sessions.flux` deriving sessions (start, end, energy, solar share; 5-minute close rule) per data-model.md Charging Session
- [ ] T045 [US3] Build the dashboard "Monthly & yearly" in `grafana/dashboards/monthly-yearly.json` with production, consumption, import, export, self-consumption rate, EV energy and solar-powered EV share (amount and percentage), stating the calculation basis (FR-010)
- [ ] T046 [US3] Register the tasks in InfluxDB via `influxdb/init/setup-tasks.sh` and run them against existing data
- [ ] T047 [US3] Verify: read the solar-powered share for the last full month in under one minute (SC-004)

**Checkpoint**: core analysis answers are available.

---

## Phase 7: User Story 5 - Import history from the cloud (Priority: P3)

**Goal**: History before go-live, and gap repair after outages.

**Independent Test**: on an empty history, the import fills dates before go-live; rerunning
does not change point counts; totals match the vendor app within 2%.

### Tests for User Story 5

- [ ] T048 [P] [US5] Unit test for parsing recorded cloud day records into measurements in `importer/tests/unit/test_parse_history.py` using fixtures in `importer/tests/fixtures/`
- [ ] T049 [P] [US5] Unit test for rate-limit handling and resumable progress in `importer/tests/unit/test_ratelimit.py` (FR-013)
- [ ] T050 [P] [US5] Integration test for idempotent import (run twice, same point count) against a throwaway InfluxDB in `importer/tests/integration/test_idempotent.py`

### Implementation for User Story 5

- [ ] T051 [US5] Implement the history parser in `importer/src/myenergi_importer/history.py` mapping cloud fields to `Measurement` (`Measurement.quantity`, `Measurement.phase`, `Measurement.source` = `cloud`) with unit conversion found in discovery
- [ ] T052 [US5] Implement the backfill command in `importer/src/myenergi_importer/backfill.py` iterating days from the earliest available date, respecting the rate limit, resumable, writing a `backfill_run` record (data-model.md Backfill Run.kind, Backfill Run.outcome)
- [ ] T053 [US5] Implement the daily repair command in `importer/src/myenergi_importer/repair.py` re-reading the last N days and filling gaps, and schedule it in `compose/docker-compose.yml`
- [ ] T054 [US5] Mark imported coarser history distinguishably (`value_quality`, data-model.md Measurement.value_quality) and show the earliest available date on the "Monthly & yearly" dashboard in `grafana/dashboards/monthly-yearly.json`
- [ ] T055 [US5] Run the initial backfill, compare monthly totals with the myenergi app (within 2%, SC-007) and rerun to confirm no duplicates

**Checkpoint**: full history available; outages repairable (SC-010).

---

## Phase 8: User Story 6 - Query and export history (Priority: P3)

**Goal**: Custom queries and CSV export for what-if analysis.

**Independent Test**: export one year of daily data and open it correctly in a spreadsheet.

- [ ] T056 [P] [US6] Build the dashboard "Explore & export" in `grafana/dashboards/explore-export.json` with variables for date range, quantities and resolution (minute, hour, day, month)
- [ ] T057 [P] [US6] Write the parameterised export Flux query in `influxdb/tasks/export-query.flux` producing the columns defined in `contracts/export-format.md` (missing values as empty, never zero)
- [ ] T058 [US6] Document how to export and run what-if analysis (for example adding a battery) in `docs/export-and-analysis.md`
- [ ] T059 [US6] Verify: export one year of daily data in under one minute and open it in a spreadsheet (SC-008)

---

## Phase 9: Polish & Cross-Cutting Concerns

- [ ] T060 [P] Add a Flux/compose-level check that retention matches the plan (2 years raw) in `scripts/check.sh` (FR-006)
- [ ] T061 [P] Document the backup: Synology backup task covering the volume root and a scheduled InfluxDB backup command in `docs/backup.md` (FR-019, research.md R6)
- [ ] T062 [P] Document the device inventory and automation intent (constitution Development Workflow) in `docs/inventory.md`
- [ ] T063 Run the full quickstart validation (`specs/001-home-energy-data-platform/quickstart.md`) and record the results of SC-001 to SC-010 in `docs/validation-results.md`
- [ ] T064 Review the plan's Complexity Tracking items (anonymous Grafana viewer, UI-configured integration) and record the household's acceptance in `docs/decisions.md`

---

## Dependencies & Execution Order

- Setup (Phase 1) → Foundational (Phase 2) → all user stories.
- **US1 (discovery)** goes first: its findings may change tasks in US2 to US6 (T023 updates the design documents). Re-check this file after T023.
- **US2** needs the foundation; **US4** needs US2 data; **US3** needs US2 data and benefits from US5; **US5** needs US1's client and the foundation; **US6** needs data from US2 or US5.
- Within a story: tests → implementation → verification.

## Parallel Opportunities

- Setup: T003, T004, T005 together.
- Foundational: T007, T008, T009 together; then T012, T013 together.
- US1: T016 and T017 together. US3: T039, T040, T043, T044. US5: T048, T049, T050. US6: T056, T057.
- After T023, US2 (T025 to T030) and US5 code (T048 to T053) can proceed in parallel by different people or sessions.

## Implementation Strategy

- **MVP**: Phases 1, 2 and 3 (discovery) deliver the first verified facts. The first usable
  increment is MVP + US2 (live dashboard).
- **Incremental delivery**: add US4 (trust), then US3 (answers), then US5 (history), then US6.
- Stop after each checkpoint and validate with the matching quickstart step.
