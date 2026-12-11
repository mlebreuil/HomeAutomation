# Export and what-if analysis

All data stays on the NAS. There are two ways to get it out as CSV (contracts/export-format.md):
columns `timestamp_utc, timestamp_local, device, quantity, phase, value, unit, resolution`;
a period without data is a row with an **empty** `value`, never zero; energies are in Wh.

## 1. From Grafana ("Explore & export")

1. Open the dashboard **Explore & export**, pick the quantities and the resolution (`minute`,
   `hour`, `day`, `month`) and set the date range at the top right.
2. In the panel **Export table** open the panel menu → **Inspect** → **Data** → **Download CSV**.

A year of daily data is 365 rows per quantity and downloads in a few seconds (SC-008). Minute
resolution over long ranges is large; prefer hour or day for long periods.

## 2. A custom range with the parameterised query

1. In the InfluxDB UI (admin login) open **Data Explorer → Script Editor**.
2. Paste `influxdb/tasks/export-query.flux` and edit the block between `PARAMETERS BEGIN` and
   `PARAMETERS END`: time zone, `start`, `stop`, `quantities`, `resolution`.
3. Submit, then use **Download CSV**.

Quantities: `grid_import`, `grid_export`, `generation`, `house_consumption` (derived: import +
generation - export), `ev_charge`. Generation and consumption can be missing for early days where
the cloud's generation clamp did not measure (the importer skips them; see
`docs/discovery/findings.md`).

## 3. What-if analysis (example: adding a battery)

Export `grid_import`, `grid_export` and `generation` at **hour** resolution (minute for more
accuracy) for a full year, then in a spreadsheet:

1. Add a column *battery state* (kWh). Start at 0, capacity C, usable power limit P.
2. For each row, the surplus is `grid_export`; the battery charges with `min(surplus, P·dt, C - state)`.
3. The deficit is `grid_import`; the battery discharges with `min(deficit, P·dt, state)`.
4. New import = import - discharge; new export = export - charge; compare the yearly sums with
   the originals to see the saved import and the new self-consumption rate
   (`(generation - new export) / generation`).

The shorter the resolution, the closer the result: with hourly rows the battery cannot react to
minute-level swings. Keep the assumptions (capacity, power, round-trip efficiency) in a spreadsheet
sheet next to the data.
