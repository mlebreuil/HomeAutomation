# Data Model: Home Energy Data Platform

Storage is time-series (InfluxDB). Names below are the contract; see
[contracts/influxdb-schema.md](contracts/influxdb-schema.md) for tags and fields.

## Entities

### Device
- **Fields**: `device` (id: `zappi`, `harvi`), `type`, `phases` (1 or 3; both devices are 3 by
  their clamps, not by the Zappi's `phaseSetting`), `serial`
  (anonymised in the repo), `last_seen`, `status` (`reporting`, `silent`, `access_problem`, `unknown`).
- **Identity**: device id is unique. Created from discovery output; not user-editable.

### Measurement (point in `energy_raw`)
- **Tags**: `device`, `quantity` (`grid_import`, `grid_export`, `generation`, `house_consumption`,
  `ev_charge`), `phase` (`1`,`2`,`3`,`total`), `source` (`live`, `cloud`).
- **Fields**: `power_w` (live) or `energy_wh` (per minute, cloud; the cloud gives joules, which
  the importer converts to Wh), `resolution` (`live`, `minute`, `hour`; confirmed by discovery:
  the cloud has no `day` resolution, and `day` is not an input value).
- **Availability (discovery)**: `generation` per phase live only (Harvi), as a total in cloud
  history; `grid_import` and `grid_export` per phase live and in cloud history; `ev_charge`
  per phase live only, as a total in cloud history; `house_consumption` is derived (import +
  generation - export), never read. The Harvi has live data only (no cloud history).
- **Identity**: (`device`, `quantity`, `phase`, `source`, timestamp). Writing the same identity
  again overwrites it: no duplicates after repeated backfill (FR-013).
- **Storage**: stored as InfluxDB measurement `myenergi_live` (`source` = `live`, field
  `power_w`) or `myenergi_minute` (`source` = `cloud`, field `energy_wh`), both in the
  `energy_raw` bucket. Summaries are stored as measurement `energy_summary` (tag `period`:
  `hour`, `day`, `month`). See `contracts/influxdb-schema.md`.
- **Validation**: missing values are never written as zero; invalid values are dropped and
  counted in the `health` bucket.

### Energy Flow Summary (points in `energy_hourly`, `energy_daily`, `energy_monthly`)
- **Fields**: `production_wh`, `consumption_wh`, `import_wh`, `export_wh`, `ev_wh`,
  `ev_solar_wh`, `ev_grid_wh`, `self_consumption_ratio`, `ev_solar_ratio`, `coverage` (share of
  the period that had data).
- **Rules**: hourly, daily and monthly summaries are computed from per-minute cloud records
  (research.md R3). `ev_grid_wh` is the sum over minutes of `min(ev, import)`;
  `ev_solar_wh = ev_wh - ev_grid_wh`. `self_consumption_ratio = (production - export) /
  production` when production > 0. `ev_solar_ratio = ev_solar_wh / ev_wh` when `ev_wh > 0`.
  Ratios for any period are computed from that period's summed energies.
- **Yearly views**: derived on demand from `energy_monthly`, grouped by local calendar year;
  no yearly points or bucket are stored. Sum additive energy fields, then recompute ratios from
  the annual sums rather than averaging monthly ratios. Calculate yearly `coverage` as the
  duration-weighted combination of monthly coverage values using each month's actual duration
  in the configured time zone.

### Collection Gap (points in `health`)
- **Fields**: `start` (the point's time), `end` (stored as `end_ms`), `minutes`, `cause` (`collector`,
  `connection`, `cloud`, `access`, `device`), `device` (`zappi` or `harvi` for cause `device`; `all`
  for the causes that affect every device), `state` (`open`, `closed`, `repaired`).
- **State transitions**: `open` (silence exceeds threshold) → `closed` (data resumes) →
  optionally `repaired` (importer filled the period from cloud history).
- **Derivation**: gaps are opened from the live series and the health signals (collector
  heartbeat, internet probe, cloud reachability, API-access sensor, device last-seen), and closed when live data resumes. A gap
  becomes `repaired` only when per-minute cloud data exists for the whole period; the live view
  still shows the period as a gap, and only the summaries use the repaired data. A gap stays
  unrepaired if the cloud no longer holds the data (an explained gap, SC-003).

### Health Status (current values in `health`)
- **Fields**: `component` (`collector`, `cloud`, `zappi`, `harvi`, `storage`), `state`, `last_seen`
  (Unix seconds); for `storage` also `free_percent` and `warning` (true below 15% free).
- **State values**: `reporting` (data arrived within the silence threshold), `silent` (no data
  for longer than the threshold; the cause is in Collection Gap.cause), `access_problem` (the
  cloud refused access), `unknown` (no data yet, for example just after a restart).

### Backfill Run (points in `health`)
- **Fields**: `run_id`, `kind` (`initial`, `daily_repair`), `range_start`, `range_end`,
  `points_written`, `outcome` (`complete`, `partial`, `failed`), `earliest_available` (from discovery).
- **Outcome values**: `complete` (whole requested range imported), `partial` (stopped early,
  for example by a rate limit; the next run resumes it), `failed` (nothing usable imported; the
  error is logged).

### Discovery Findings
- A Markdown document with sample excerpts, see
  [contracts/discovery-findings-template.md](contracts/discovery-findings-template.md).

### Export
- Not stored; produced on demand, see [contracts/export-format.md](contracts/export-format.md).

## Relationships

- A Device has many Measurements and many Collection Gaps.
- Energy Flow Summaries are derived from Measurements.
- A Backfill Run can close a Collection Gap by writing Measurements for its period.

## Volume

About 8 million points per device-year at full resolution; summaries are negligible.
