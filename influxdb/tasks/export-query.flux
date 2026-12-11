import "array"
import "date"
import "dict"
import "strings"
import "timezone"

// Parameterised export (contracts/export-format.md). Run it in the InfluxDB UI (Data Explorer,
// script editor) with an admin login after editing the parameters, or use the "Explore & export"
// dashboard in Grafana, which fills the same parameters from its variables.
//
// Output columns: timestamp_utc, timestamp_local, device, quantity, phase, value, unit,
// resolution. A period without data is a row with an empty value, never zero.

// PARAMETERS BEGIN
option location = timezone.location(name: "Europe/Paris")

start = 2026-01-01T00:00:00Z
stop = 2027-01-01T00:00:00Z
quantities = ["grid_import", "grid_export", "generation", "house_consumption", "ev_charge"]
resolution = "day" // minute, hour, day or month
// PARAMETERS END

// Summaries use their own field names.
summaryField = dict.fromList(
    pairs: [
        {key: "grid_import", value: "import_wh"},
        {key: "grid_export", value: "export_wh"},
        {key: "generation", value: "production_wh"},
        {key: "house_consumption", value: "consumption_wh"},
        {key: "ev_charge", value: "ev_wh"},
    ],
)
fieldQuantity = dict.fromList(
    pairs: [
        {key: "import_wh", value: "grid_import"},
        {key: "export_wh", value: "grid_export"},
        {key: "production_wh", value: "generation"},
        {key: "consumption_wh", value: "house_consumption"},
        {key: "ev_wh", value: "ev_charge"},
    ],
)
fields = array.map(arr: quantities, fn: (x) => dict.get(dict: summaryField, key: x, default: x))
window = if resolution == "minute" then 1m else if resolution == "hour" then 1h else if resolution == "day" then 1d else 1mo
bucket = if resolution == "hour" then "energy_hourly" else if resolution == "day" then "energy_daily" else "energy_monthly"
pad = (n) => if n < 10 then "0" + string(v: n) else string(v: n)

raw =
    if resolution == "minute" then
        from(bucket: "energy_raw")
            |> range(start: start, stop: stop)
            |> filter(
                fn: (r) =>
                    r._measurement == "myenergi_minute" and r._field == "energy_wh" and r.device == "zappi" and r.phase == "total" and contains(value: r.quantity, set: quantities),
            )
            |> keep(columns: ["_start", "_stop", "_time", "_value", "quantity"])
    else
        from(bucket: bucket)
            |> range(start: start, stop: stop)
            |> filter(fn: (r) => r._measurement == "energy_summary" and contains(value: r._field, set: fields))
            |> map(fn: (r) => ({r with quantity: dict.get(dict: fieldQuantity, key: r._field, default: r._field)}))
            |> keep(columns: ["_start", "_stop", "_time", "_value", "quantity"])

raw
    |> group(columns: ["quantity"])
    |> aggregateWindow(every: window, fn: last, createEmpty: true, timeSrc: "_start")
    |> map(
        fn: (r) =>
            ({
                timestamp_utc: string(v: r._time),
                timestamp_local: string(v: date.year(t: r._time)) + "-" + pad(n: date.month(t: r._time)) + "-" + pad(n: date.monthDay(t: r._time)) + " " + pad(n: date.hour(t: r._time)) + ":" + pad(n: date.minute(t: r._time)),
                device: "zappi",
                quantity: r.quantity,
                phase: "total",
                value: r._value,
                unit: "Wh",
                resolution: resolution,
            }),
    )
    |> group()
    |> sort(columns: ["timestamp_utc", "quantity"])
