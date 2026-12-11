# Implementation Plan: Home Energy Data Platform

**Branch**: `001-home-energy-data-platform` | **Date**: 2026-11-22 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-home-energy-data-platform/spec.md`

## Summary

Collect myenergi (Zappi + Harvi) data from the myenergi cloud, store it at home, and expose
dashboards, health and export. The approach follows the constitution's base stack:

1. **Discovery first (story 1)**: a small read-only script explores the myenergi cloud API and
   produces `docs/discovery/findings.md` plus anonymised samples. Its findings confirm or
   adjust the decisions marked *(verify in discovery)* in [research.md](research.md).
2. **Live collection**: Home Assistant with the maintained `ha-myenergi` integration, writing to
   InfluxDB through Home Assistant's built-in InfluxDB integration (constitution Principle VI).
   Configure the InfluxDB connection through its UI config entry; keep entity filters and
   measurement options in YAML.
3. **History and gap repair**: one small custom importer (the only custom code, justified in
   Complexity Tracking) reads the cloud's per-day history and writes it to InfluxDB. Run the
   initial backfill manually once; run daily repairs manually or schedule them through Synology
   Task Scheduler. Both are one-shot Compose jobs, not continuously running services.
   All Compose services use host networking to use the NAS DNS configuration; InfluxDB is
   reached at `127.0.0.1:8086`.
4. **Storage**: InfluxDB with full-resolution data and hourly/daily/monthly summaries retained
   indefinitely. Summary buckets are built by InfluxDB tasks. Yearly views are derived at query
   time from monthly summaries; no yearly bucket is stored.
5. **Dashboards**: Grafana, provisioned from files in the repo: live/daily, monthly/yearly
   (yearly values aggregated from monthly summaries), solar-powered EV share, health and gaps,
   and an explore/export view.

## Technical Context

**Language/Version**: Python 3.12 (importer and discovery script only); Flux (InfluxDB tasks and
queries); YAML (Home Assistant, Compose, Grafana provisioning)

**Primary Dependencies**: Home Assistant Core (pinned) + `ha-myenergi` (pinned release,
vendored); InfluxDB 2.7 line (pinned); Grafana OSS (pinned); `httpx`, `influxdb-client`,
`pydantic` for the importer

**Storage**: InfluxDB 2.x buckets on mapped volumes on the NAS (see research.md R4)

**Testing**: pytest with recorded (anonymised) API fixtures for the importer; `docker compose
config`, Home Assistant `check_config`, `yamllint`, and Flux query tests against a throwaway
InfluxDB for the solar-share and gap queries

**Target Platform**: Synology DS725+ (x86-64, DSM, Container Manager, Docker Compose)

**Project Type**: Infrastructure/configuration repository with one small Python service
(containerised stack, not a conventional application)

**Performance Goals**: live data visible within the cloud's refresh interval (found in discovery);
dashboards load in a few seconds for 1 year of daily data; 1 year export under 1 minute (SC-008)

**Constraints**: only the myenergi cloud as data source; cloud rate limits (found in discovery);
read-only toward devices; no secrets in the repo; LAN-only access enforced by the household
operator through NAS/router settings (outside project implementation scope); DS725+ CPU/RAM/disk
limits; non-privileged containers; pinned image tags

**Scale/Scope**: one site, two devices; roughly 15 measurements at 1-minute resolution, about
8 million points per year at full resolution, well within NAS limits (research.md R4)

## Constitution Check

*GATE: passes with the justified items recorded in Complexity Tracking. Re-checked after design.*

| Principle / constraint | Status | Notes |
|---|---|---|
| I. Local-first | Pass with note | Monitoring is not a core automation. Collection depends on the myenergi cloud and is explicitly **non-essential** (read-only analytics); storage and dashboards stay local and work offline. Local-fallback is deferred to a later feature. |
| II. Safe failure | Pass | No actuators are controlled. FR-017 is met by using read-only calls in the importer and by not exposing `ha-myenergi` control entities (research.md R7). |
| III. Declarative config | Pass with justified exception | The `ha-myenergi` config entry is created by a committed setup script and InfluxDB filters/options remain in YAML. Home Assistant requires the InfluxDB connection as a UI config entry; its credentials are stored in persistent `.storage` (see Complexity Tracking). |
| IV. Test & validate | Pass | Test strategy in Technical Context; validation steps in [quickstart.md](quickstart.md). |
| V. Simplicity & observability | Pass | One extra container (importer), justified. Health view and logs answer "why is there a gap?". |
| VI. Maintained integrations | Pass with justification | `ha-myenergi` and the built-in InfluxDB integration are used. Custom importer needed because no maintained integration backfills vendor history. |
| Platform: Docker/Compose, pinned tags, no privileged | Pass | See research.md R5, R6. |
| Platform: resources, retention/downsampling | Pass | Indefinite full-resolution retention and summaries; storage growth is monitored through the free-space warning (FR-022), with per-container limits. |
| Platform: persistence and backup | Pass | All data on mapped volumes under one shared folder; the InfluxDB snapshot, which holds the data that cannot be rebuilt, is written daily to a `backups` shared folder covered by Synology Hyper Backup. |
| Security: secrets outside VCS | Pass | `.env` is ignored; Home Assistant stores its InfluxDB config-entry token in persistent `.storage`; `.env.example` contains variable names only. |
| Security: network-exposed services require authentication | Pass | Grafana anonymous access is disabled; households use a shared read-only viewer account; admin, InfluxDB and Home Assistant require their own logins. LAN-only perimeter enforcement is the household operator's responsibility and is outside project implementation scope. |

## Project Structure

### Documentation (this feature)

```text
specs/001-home-energy-data-platform/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── influxdb-schema.md
│   ├── export-format.md
│   └── discovery-findings-template.md
└── tasks.md              # created later by /speckit-tasks
```

### Source Code (repository root)

```text
scripts/
└── check.sh                  # yamllint, ruff, pytest, compose config, retention check
.yamllint
compose/
├── docker-compose.yml        # all services, pinned tags, limits, volumes
├── VERSIONS.md               # pinned image tags and the date they were chosen
└── .env.example              # variable names only (no values)
homeassistant/
├── configuration.yaml        # influxdb: block, recorder exclusions
├── packages/myenergi.yaml    # helper sensors
├── packages/health.yaml      # cloud reachability, heartbeat
├── setup/                    # setup_myenergi.py, entity-policy.yaml
└── custom_components/myenergi/   # vendored, pinned ha-myenergi release
influxdb/
├── init/                     # setup-buckets.sh, setup-tasks.sh
├── tasks/                    # Flux tasks (downsampling, solar share, normalisation, gap detection,
                              # health status) plus entity-map.csv and probe-map.csv
└── tasks/tests/              # Flux tests (gap detection, solar share, daylight saving)
grafana/
├── provisioning/{datasources,dashboards}/
└── dashboards/               # JSON dashboards
importer/
├── pyproject.toml
├── src/myenergi_importer/    # discovery, backfill, daily repair
└── tests/{unit,integration,fixtures}/
docs/
├── discovery/
│   ├── findings.md           # discovery output (story 1)
│   └── samples/              # anonymised excerpts only
├── nas-setup.md
├── backup.md
├── export-and-analysis.md
├── inventory.md
├── validation-results.md
└── decisions.md
```

**Structure Decision**: an infrastructure repository. Compose, Home Assistant, InfluxDB and
Grafana configuration live in top-level folders named after the service; the only source code is
the `importer/` Python package, which also hosts the discovery script. Raw, un-anonymised
samples are written to a folder outside the repository on the NAS.

## Complexity Tracking

| Violation / risk | Why needed | Simpler alternative rejected because |
|---|---|---|
| Custom importer (Principle VI) | The spec needs discovery and backfill of cloud history; `ha-myenergi` only polls current values and does not import history. | Using only `ha-myenergi` leaves no history before go-live and no way to repair outage gaps (FR-013, FR-016). |
| `ha-myenergi` setup applied by a committed script (Principle III) | The integration is configured through a config flow. A small script drives that flow through Home Assistant's API with credentials from the environment, and applies a committed entity policy, so the setup is reproducible and reviewable. | Manual UI steps cannot be reviewed or reproduced. The script is extra custom code, covered by the same Principle VI justification as the importer. |
| InfluxDB connection stored as a Home Assistant config entry (Principle III) | Current Home Assistant versions require connection details in the InfluxDB UI config entry; entity filters and measurement options remain in version-controlled YAML. The entry and token are stored in persistent `.storage`. | Keeping connection fields in YAML triggers `deprecated_yaml_import_issue_invalid_config`; Home Assistant no longer accepts them in the YAML import. |
| Importer as an additional container (Principle V) | Runs scheduled jobs and one-shot backfill without adding code into Home Assistant. | Running it inside Home Assistant would create custom-integration code with a larger maintenance burden. |
