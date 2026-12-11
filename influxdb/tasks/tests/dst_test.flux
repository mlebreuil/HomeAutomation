// INCLUDE lib/summary-core.flux
import "array"
import "experimental"
import "timezone"

// Europe/Paris: 2026-03-29 has 23 hours (clocks forward at 02:00 local) and 2026-10-25 has 25
// hours (clocks back at 03:00 local). Daily windows must follow the local calendar day.
option location = timezone.location(name: "Europe/Paris")

// One minute of 100 Wh import each, at the start and the end of each local day.
// Spring: 2026-03-28T23:00Z = 29 March 00:00 local (CET), the day ends at 2026-03-29T22:00Z.
// Autumn: 2026-10-24T22:00Z = 25 October 00:00 local (CEST), the day ends at 2026-10-25T23:00Z.
minutes =
    array.from(
        rows: [
            {_time: 2026-03-28T22:59:00Z, quantity: "grid_import", _value: 100.0},
            {_time: 2026-03-28T23:00:00Z, quantity: "grid_import", _value: 100.0},
            {_time: 2026-03-29T21:59:00Z, quantity: "grid_import", _value: 100.0},
            {_time: 2026-03-29T22:00:00Z, quantity: "grid_import", _value: 100.0},
            {_time: 2026-10-24T21:59:00Z, quantity: "grid_import", _value: 100.0},
            {_time: 2026-10-24T22:00:00Z, quantity: "grid_import", _value: 100.0},
            {_time: 2026-10-25T22:59:00Z, quantity: "grid_import", _value: 100.0},
            {_time: 2026-10-25T23:00:00Z, quantity: "grid_import", _value: 100.0},
        ],
    )

got =
    minutes
        |> summarise(every: 1d)
        |> keep(columns: ["_time", "import_wh", "coverage"])

// Each day owns two of the minutes (its first and its last); the coverage is two minutes over
// the real length of the day: 1380 minutes in spring, 1500 in autumn, 1440 otherwise.
want =
    array.from(
        rows: [
            {_time: 2026-03-27T23:00:00Z, import_wh: 100.0, coverage: 1.0 / 1440.0},
            {_time: 2026-03-28T23:00:00Z, import_wh: 200.0, coverage: 2.0 / 1380.0},
            {_time: 2026-03-29T22:00:00Z, import_wh: 100.0, coverage: 1.0 / 1440.0},
            {_time: 2026-10-23T22:00:00Z, import_wh: 100.0, coverage: 1.0 / 1440.0},
            {_time: 2026-10-24T22:00:00Z, import_wh: 200.0, coverage: 2.0 / 1500.0},
            {_time: 2026-10-25T23:00:00Z, import_wh: 100.0, coverage: 1.0 / 1440.0},
        ],
    )

experimental.diff(got: got, want: want) |> yield(name: "daily_windows_follow_local_days")
