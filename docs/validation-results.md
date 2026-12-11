# Validation results

Status of the success criteria (spec.md SC-001 to SC-011). "Verified locally" means checked on the
workstation against throwaway InfluxDB 2.7.12 containers with generated data. "Verified on the NAS"
means checked against the running stack on the Synology (read-only queries, dashboards and the
household's own figures). Everything marked **Open** has not been run yet.

## Verified locally (2026-12-09)

| Check | Result |
|---|---|
| Flux tests (`scripts/run-flux-tests.sh`): gap causes and thresholds, solar share, daylight-saving days, yearly aggregation of a leap year, live normalisation | pass |
| Gap-detection, health-status and summary tasks rendered by `setup-tasks.sh` and run on seeded data: a 7-minute internet outage gives a `connection` gap and `cloud` state `silent`; a 10-minute heartbeat hole gives a `collector` gap | pass |
| `setup-tasks.sh` registers all six tasks, repeats without duplicates, `backfill-summaries` runs month by month | pass |
| All Grafana dashboard queries run against seeded data | pass |
| Home Assistant `check_config` (2026.11.2) on `configuration.yaml` and the packages | pass |
| Importer idempotency against a throwaway InfluxDB (`pytest -m integration`) | pass |
| InfluxDB backup and restore (`docs/backup.md`): 5000 = 5000 points | pass |

## Verified on the NAS (2026-12-10)

| Check | Result |
|---|---|
| Live collection (T031): Home Assistant writes `ha_native` points to `energy_raw` | pass: 542 points in 10 minutes |
| Normalisation, gap-detection and health-status tasks (every minute) and the three summary tasks (hourly, daily, monthly) | all six registered once, runs `success` |
| Summaries built from the backfill (T060): `backfill-summaries 2021-02` | `energy_hourly` 50,004 points, `energy_daily` 2,126 (every day from 2021-02-12 to 2026-12-08), `energy_monthly` 71 (2021-02 to 2026-12); average coverage 98.6%, 96.6% and 95.1% |
| Health view (`Component state` panel): cloud, collector, harvi, storage and zappi | all `reporting`; storage 94% free, warning off |
| Gap recorded for a real outage (9 Dec 19:45 to 22:17, InfluxDB unresponsive) | one `collector` gap, correct start and end, state `closed` |
| November 2026 totals against the myenergi app (T053, SC-007) | import 919.606 kWh against 919.6 (0.0%); export 75.699 against 75.7 (0.0%); generation 252.19 against 254 (-0.7%); all within 2% |
| Solar-powered EV share for the last full month (T062, SC-004) | read in 0.10 s (query); November 36.97% (98.2 of 265.7 kWh) |
| One-year daily export (T066, SC-008) | 1.4 s, 1,830 rows (366 days x 5 quantities), parsed as CSV |
| "Daily energy" dashboard (T073, FR-009): all 11 panel queries run on the NAS data | pass: daily kWh bars up to the last imported day (8 Dec), today so far from live power (2.41 kWh import, 0.15 kWh export at 07:50 local) |

The "Live & daily" dashboard shows both devices (T035, household check, 2026-12-10).

Re-import check (T053, FR-013): `backfill --start-date 2026-11-01 --end-date 2026-11-30` with a separate
progress file wrote 475,035 points; the November count (475,035) and the total (32,507,621
`myenergi_minute` points) were identical before and after, so no duplicates appear.

Outage repair (T052, SC-010, 2026-12-11): after the unplanned 152-minute outage of 9 December,
`repair` (range 5 to 11 December, 103,125 points written, outcome `complete`) marked the
`collector` gap `repaired`, and the per-minute records of 9 December are complete (1,440 of 1,440).
The importer image on the NAS had to be rebuilt first, because it predated the `repair` command.

Still open on the NAS: the deliberate outage tests T044 (internet cut) and T045 (wrong API key).

## Success criteria

| ID | Status | Result |
|---|---|---|
| SC-001 | Done | `docs/discovery/findings.md` |
| SC-002 | Done 2026-12-10 | live data arrives (T031); the "Live & daily" dashboard shows both the Zappi and the Harvi (T035); both are `reporting` |
| SC-003 | **Partial** | the 9 Dec outage was recorded once with its cause; a week of operation is still needed |
| SC-004 | Done 2026-12-10 | T062: the last full month is read in 0.10 s |
| SC-005 | **Open** | outage tests T044 and T045 on the NAS |
| SC-006 | **Open** | needs live and imported data on the dashboards |
| SC-007 | Done 2026-12-10 | November 2026 totals within 2% of the app; re-importing November left the point counts unchanged |
| SC-008 | Done 2026-12-10 | T066: one year of daily data in 1.4 s |
| SC-009 | Done 2026-11 (T022) | rerun `git grep` before release |
| SC-010 | Done 2026-12-11 | T052 on a real outage: the collector gap of 9 Dec (19:45 to 22:17, 152 minutes, InfluxDB unresponsive) was marked `repaired` by `repair`; per-minute data for 9, 10 and 11 Dec is complete (1,440, 1,439 and the day so far); run `complete`, 103,125 points written |
| SC-011 | **Partial** | storage free space is read (94%); the warning below 15% has not been triggered |

Count query for later restores and checks:
`from(bucket:"energy_raw") |> range(start: 2000-01-01T00:00:00Z) |> filter(fn: (r) => r._measurement == "myenergi_minute" and r._field == "energy_wh") |> count() |> group() |> sum()`.
