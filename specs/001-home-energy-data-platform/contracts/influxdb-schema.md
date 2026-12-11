# Contract: InfluxDB schema

| Bucket | Retention | Content |
|---|---|---|
| `energy_raw` | infinite | Per-minute (cloud) and live measurements |
| `energy_hourly` | infinite | Hourly summaries |
| `energy_daily` | infinite | Daily summaries (local-time days) |
| `energy_monthly` | infinite | Monthly summaries (local-time months) |
| `health` | 1 year | Derived health results (gaps, status), device records and backfill runs |

## Measurements

- `ha_native` (written by Home Assistant's InfluxDB integration): tags `domain` and `entity_id`
  (the entity's object ID without its domain prefix), field `value`; serial-free myenergi helper
  entities and health probes only. Raw integration entities are not included. The normalisation
  task joins helpers using the full ID reconstructed as `domain + "." + entity_id`. `myenergi_live`
  is produced from the helper entities by the normalisation task using
  `influxdb/tasks/entity-map.csv`; the probe entities
  are read directly by the gap-detection and health-status tasks through
  `influxdb/tasks/probe-map.csv` (entity_id → component).
- `myenergi_minute` (source = cloud): tags `device`, `quantity`, `phase`, `source`; fields
  `energy_wh`, `resolution`.
- `myenergi_live` (source = live): tags `device`, `quantity`, `phase`, `source`; fields `power_w`, `resolution` (= `live`).
- `energy_summary`: fields listed in data-model.md; tag `period` (`hour`, `day`, `month`).
- `collection_gap` (tags `device`, `cause`; fields `end_ms`, `minutes`, `state`), `health_status`
  (tag `component`; fields `state`, `last_seen`, `free_percent`, `warning`), `backfill_run`: see
  data-model.md. `importer_access` (tag `cause` = `access`, field `refused`) records a key refused
  to the importer.

## Rules

- Timestamps in UTC; a day is a local-time day.
- `energy_summary` stores only `hour`, `day` and `month` periods. Yearly views are derived at
  query time from `energy_monthly`; no `energy_yearly` bucket or yearly points are stored.
- Yearly energy fields are sums of the monthly values for the local calendar year. Ratios are
  recomputed from those annual sums, not averaged from monthly ratios; yearly coverage is
  weighted by each month's actual duration in the configured time zone.
- No point is written for missing data.
- Units are in field names (`_w`, `_wh`); percentages are ratios 0..1.
- Tokens are scoped per consumer: Home Assistant (write `energy_raw`, `health`), importer
  (write `energy_raw`, `health`), Grafana (read all).
- Flux tasks use a dedicated `tasks` token (read `energy_raw` and `health`; write `energy_hourly`,
  `energy_daily`, `energy_monthly`, `energy_raw`, `health`; create and update tasks) and are
  registered with it.
