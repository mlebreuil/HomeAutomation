# Contract: exports

- **Format**: CSV, UTF-8, comma separated, header row, one row per timestamp and series.
- **Columns**: `timestamp_utc` (ISO 8601), `timestamp_local`, `device`, `quantity`, `phase`,
  `value`, `unit`, `resolution`.
- **Resolution choices**: `minute`, `hour`, `day`, `month`.
- **Access**: Grafana panel/Explore CSV download, or the documented parameterised Flux query
  (start, stop, quantities, resolution) run in the InfluxDB UI with an admin login.
- **Guarantees**: missing periods are rows with an empty `value`, never zero; units are
  always present.
