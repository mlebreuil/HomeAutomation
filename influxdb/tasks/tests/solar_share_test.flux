// INCLUDE lib/summary-core.flux
import "array"
import "experimental"
import "timezone"

option location = timezone.location(name: "Europe/Paris")

// Per minute: ev_grid = min(ev, import); ev_solar = ev - ev_grid. Minute 1: all solar (no import),
// minute 2: partly grid (ev 3000, import 1000), minute 3: all grid (ev 2000, import 5000).
minutes =
    array.from(
        rows: [
            {_time: 2026-06-10T10:00:00Z, quantity: "ev_charge", _value: 4000.0},
            {_time: 2026-06-10T10:00:00Z, quantity: "grid_import", _value: 0.0},
            {_time: 2026-06-10T10:00:00Z, quantity: "grid_export", _value: 100.0},
            {_time: 2026-06-10T10:00:00Z, quantity: "generation", _value: 5000.0},
            {_time: 2026-06-10T10:01:00Z, quantity: "ev_charge", _value: 3000.0},
            {_time: 2026-06-10T10:01:00Z, quantity: "grid_import", _value: 1000.0},
            {_time: 2026-06-10T10:01:00Z, quantity: "grid_export", _value: 0.0},
            {_time: 2026-06-10T10:01:00Z, quantity: "generation", _value: 4000.0},
            {_time: 2026-06-10T10:02:00Z, quantity: "ev_charge", _value: 2000.0},
            {_time: 2026-06-10T10:02:00Z, quantity: "grid_import", _value: 5000.0},
            {_time: 2026-06-10T10:02:00Z, quantity: "grid_export", _value: 0.0},
            {_time: 2026-06-10T10:02:00Z, quantity: "generation", _value: 0.0},
        ],
    )

got =
    minutes
        |> summarise(every: 1h)
        |> map(fn: (r) => ({r with ev_grid_wh: r.ev_grid_wh, ev_solar_wh: r.ev_solar_wh, ev_solar_ratio: r.ev_solar_ratio}))
        |> keep(columns: ["_time", "ev_wh", "ev_grid_wh", "ev_solar_wh", "ev_solar_ratio", "production_wh", "export_wh", "self_consumption_ratio"])

// ev = 9000, ev_grid = 0 + 1000 + 2000 = 3000, ev_solar = 6000 (ratio 2/3).
// production = 9000, export = 100, self consumption = 8900 / 9000.
want =
    array.from(
        rows: [
            {
                _time: 2026-06-10T10:00:00Z,
                ev_wh: 9000.0,
                ev_grid_wh: 3000.0,
                ev_solar_wh: 6000.0,
                ev_solar_ratio: 6000.0 / 9000.0,
                production_wh: 9000.0,
                export_wh: 100.0,
                self_consumption_ratio: 8900.0 / 9000.0,
            },
        ],
    )

experimental.diff(got: got, want: want) |> yield(name: "ev_split_per_minute")

// No grid import at all: the whole EV energy is solar (ratio 1); no EV energy: no ratio.
solarOnly =
    array.from(
        rows: [
            {_time: 2026-06-10T10:00:00Z, quantity: "ev_charge", _value: 1000.0},
            {_time: 2026-06-10T10:00:00Z, quantity: "grid_import", _value: 0.0},
            {_time: 2026-06-10T10:01:00Z, quantity: "ev_charge", _value: 1000.0},
            {_time: 2026-06-10T10:01:00Z, quantity: "grid_import", _value: 0.0},
        ],
    )
        |> summarise(every: 1h)
        |> keep(columns: ["ev_solar_ratio", "ev_grid_wh"])

experimental.diff(
    got: solarOnly,
    want: array.from(rows: [{ev_solar_ratio: 1.0, ev_grid_wh: 0.0}]),
)
    |> yield(name: "solar_only")

noEv =
    array.from(
        rows: [
            {_time: 2026-06-10T10:00:00Z, quantity: "ev_charge", _value: 0.0},
            {_time: 2026-06-10T10:00:00Z, quantity: "grid_import", _value: 500.0},
        ],
    )
        |> summarise(every: 1h)
        |> filter(fn: (r) => exists r.ev_solar_ratio)

noEv |> yield(name: "no_ratio_without_ev")
