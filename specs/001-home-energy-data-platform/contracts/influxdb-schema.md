# Contract: InfluxDB schema

| Bucket | Retention | Content |
|---|---|---|
| `energy_raw` | 2 years | Per-minute (cloud) and live measurements |
| `energy_hourly` | infinite | Hourly summaries |
| `energy_daily` | infinite | Daily summaries (local-time days) |
| `energy_monthly` | infinite | Monthly summaries (local-time months) |
| `health` | 1 year | Heartbeat, reachability, last-seen, gaps, backfill runs |

## Measurements

- `myenergi_minute` (source = cloud): tags `device`, `quantity`, `phase`, `source`; fields
  `energy_wh`, `value_quality`, `resolution`.
- `myenergi_live` (source = live): tags `device`, `quantity`, `phase`, `source`; fields `power_w`, `value_quality`, `resolution` (= `live`).
- `energy_summary`: fields listed in data-model.md; tag `period` (`hour`, `day`, `month`).
- `collection_gap`, `health_status`, `backfill_run`: see data-model.md.

## Rules

- Timestamps in UTC; a day is a local-time day.
- No point is written for missing data.
- Units are in field names (`_w`, `_wh`); percentages are ratios 0..1.
- Tokens are scoped per consumer: Home Assistant (write `energy_raw`, `health`), importer
  (write `energy_raw`, `health`), Grafana (read all).
