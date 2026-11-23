# Contract: InfluxDB schema

| Bucket | Retention | Content |
|---|---|---|
| `energy_raw` | 2 years | Per-minute (cloud) and live measurements |
| `energy_hourly` | infinite | Hourly summaries |
| `energy_daily` | infinite | Daily summaries (local-time days) |
| `energy_monthly` | infinite | Monthly summaries (local-time months) |
| `health` | 1 year | Derived health results (gaps, status), device records and backfill runs |

## Measurements

- `ha_native` (written by Home Assistant's InfluxDB integration): tag `entity_id`, field `value`;
  myenergi entities and the health probe entities. `myenergi_live` is produced from the myenergi
  entities by the normalisation task using `influxdb/tasks/entity-map.csv`; the probe entities
  are read directly by the gap-detection and health-status tasks through
  `influxdb/tasks/probe-map.csv` (entity_id → component).
- `myenergi_minute` (source = cloud): tags `device`, `quantity`, `phase`, `source`; fields
  `energy_wh`, `resolution`.
- `myenergi_live` (source = live): tags `device`, `quantity`, `phase`, `source`; fields `power_w`, `resolution` (= `live`).
- `energy_summary`: fields listed in data-model.md; tag `period` (`hour`, `day`, `month`).
- `collection_gap`, `health_status`, `backfill_run`: see data-model.md.

## Rules

- Timestamps in UTC; a day is a local-time day.
- No point is written for missing data.
- Units are in field names (`_w`, `_wh`); percentages are ratios 0..1.
- Tokens are scoped per consumer: Home Assistant (write `energy_raw`, `health`), importer
  (write `energy_raw`, `health`), Grafana (read all).
- Flux tasks use a dedicated `tasks` token (read `energy_raw` and `health`; write `energy_hourly`,
  `energy_daily`, `energy_monthly`, `energy_raw`, `health`) and are registered with it.
