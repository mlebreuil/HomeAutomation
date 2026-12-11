// INCLUDE lib/yearly-core.flux
import "array"
import "experimental"
import "timezone"

// T072: the yearly view of 2024 (a leap year, local calendar year in Europe/Paris) is derived from
// its twelve monthly summaries. Month m has production 1000*m, export 10*m*m, EV 500*m (of which
// 10*m*m from the grid) and import 300*m Wh, so the monthly ratios differ from month to month. February has coverage
// 0.5 and December 0.9; the others 1.0.
option location = timezone.location(name: "Europe/Paris")

monthly =
    array.from(
        rows: [
            {_time: 2023-12-31T23:00:00Z, _field: "production_wh", _value: 1000.0},
            {_time: 2023-12-31T23:00:00Z, _field: "export_wh", _value: 10.0},
            {_time: 2023-12-31T23:00:00Z, _field: "ev_wh", _value: 500.0},
            {_time: 2023-12-31T23:00:00Z, _field: "ev_grid_wh", _value: 10.0},
            {_time: 2023-12-31T23:00:00Z, _field: "ev_solar_wh", _value: 490.0},
            {_time: 2023-12-31T23:00:00Z, _field: "import_wh", _value: 300.0},
            {_time: 2023-12-31T23:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2023-12-31T23:00:00Z, _field: "self_consumption_ratio", _value: 0.99},
            {_time: 2023-12-31T23:00:00Z, _field: "ev_solar_ratio", _value: 0.98},
            {_time: 2024-01-31T23:00:00Z, _field: "production_wh", _value: 2000.0},
            {_time: 2024-01-31T23:00:00Z, _field: "export_wh", _value: 40.0},
            {_time: 2024-01-31T23:00:00Z, _field: "ev_wh", _value: 1000.0},
            {_time: 2024-01-31T23:00:00Z, _field: "ev_grid_wh", _value: 40.0},
            {_time: 2024-01-31T23:00:00Z, _field: "ev_solar_wh", _value: 960.0},
            {_time: 2024-01-31T23:00:00Z, _field: "import_wh", _value: 600.0},
            {_time: 2024-01-31T23:00:00Z, _field: "coverage", _value: 0.5},
            {_time: 2024-01-31T23:00:00Z, _field: "self_consumption_ratio", _value: 0.98},
            {_time: 2024-01-31T23:00:00Z, _field: "ev_solar_ratio", _value: 0.96},
            {_time: 2024-02-29T23:00:00Z, _field: "production_wh", _value: 3000.0},
            {_time: 2024-02-29T23:00:00Z, _field: "export_wh", _value: 90.0},
            {_time: 2024-02-29T23:00:00Z, _field: "ev_wh", _value: 1500.0},
            {_time: 2024-02-29T23:00:00Z, _field: "ev_grid_wh", _value: 90.0},
            {_time: 2024-02-29T23:00:00Z, _field: "ev_solar_wh", _value: 1410.0},
            {_time: 2024-02-29T23:00:00Z, _field: "import_wh", _value: 900.0},
            {_time: 2024-02-29T23:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-02-29T23:00:00Z, _field: "self_consumption_ratio", _value: 0.97},
            {_time: 2024-02-29T23:00:00Z, _field: "ev_solar_ratio", _value: 0.94},
            {_time: 2024-03-31T22:00:00Z, _field: "production_wh", _value: 4000.0},
            {_time: 2024-03-31T22:00:00Z, _field: "export_wh", _value: 160.0},
            {_time: 2024-03-31T22:00:00Z, _field: "ev_wh", _value: 2000.0},
            {_time: 2024-03-31T22:00:00Z, _field: "ev_grid_wh", _value: 160.0},
            {_time: 2024-03-31T22:00:00Z, _field: "ev_solar_wh", _value: 1840.0},
            {_time: 2024-03-31T22:00:00Z, _field: "import_wh", _value: 1200.0},
            {_time: 2024-03-31T22:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-03-31T22:00:00Z, _field: "self_consumption_ratio", _value: 0.96},
            {_time: 2024-03-31T22:00:00Z, _field: "ev_solar_ratio", _value: 0.92},
            {_time: 2024-04-30T22:00:00Z, _field: "production_wh", _value: 5000.0},
            {_time: 2024-04-30T22:00:00Z, _field: "export_wh", _value: 250.0},
            {_time: 2024-04-30T22:00:00Z, _field: "ev_wh", _value: 2500.0},
            {_time: 2024-04-30T22:00:00Z, _field: "ev_grid_wh", _value: 250.0},
            {_time: 2024-04-30T22:00:00Z, _field: "ev_solar_wh", _value: 2250.0},
            {_time: 2024-04-30T22:00:00Z, _field: "import_wh", _value: 1500.0},
            {_time: 2024-04-30T22:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-04-30T22:00:00Z, _field: "self_consumption_ratio", _value: 0.95},
            {_time: 2024-04-30T22:00:00Z, _field: "ev_solar_ratio", _value: 0.9},
            {_time: 2024-05-31T22:00:00Z, _field: "production_wh", _value: 6000.0},
            {_time: 2024-05-31T22:00:00Z, _field: "export_wh", _value: 360.0},
            {_time: 2024-05-31T22:00:00Z, _field: "ev_wh", _value: 3000.0},
            {_time: 2024-05-31T22:00:00Z, _field: "ev_grid_wh", _value: 360.0},
            {_time: 2024-05-31T22:00:00Z, _field: "ev_solar_wh", _value: 2640.0},
            {_time: 2024-05-31T22:00:00Z, _field: "import_wh", _value: 1800.0},
            {_time: 2024-05-31T22:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-05-31T22:00:00Z, _field: "self_consumption_ratio", _value: 0.94},
            {_time: 2024-05-31T22:00:00Z, _field: "ev_solar_ratio", _value: 0.88},
            {_time: 2024-06-30T22:00:00Z, _field: "production_wh", _value: 7000.0},
            {_time: 2024-06-30T22:00:00Z, _field: "export_wh", _value: 490.0},
            {_time: 2024-06-30T22:00:00Z, _field: "ev_wh", _value: 3500.0},
            {_time: 2024-06-30T22:00:00Z, _field: "ev_grid_wh", _value: 490.0},
            {_time: 2024-06-30T22:00:00Z, _field: "ev_solar_wh", _value: 3010.0},
            {_time: 2024-06-30T22:00:00Z, _field: "import_wh", _value: 2100.0},
            {_time: 2024-06-30T22:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-06-30T22:00:00Z, _field: "self_consumption_ratio", _value: 0.93},
            {_time: 2024-06-30T22:00:00Z, _field: "ev_solar_ratio", _value: 0.86},
            {_time: 2024-07-31T22:00:00Z, _field: "production_wh", _value: 8000.0},
            {_time: 2024-07-31T22:00:00Z, _field: "export_wh", _value: 640.0},
            {_time: 2024-07-31T22:00:00Z, _field: "ev_wh", _value: 4000.0},
            {_time: 2024-07-31T22:00:00Z, _field: "ev_grid_wh", _value: 640.0},
            {_time: 2024-07-31T22:00:00Z, _field: "ev_solar_wh", _value: 3360.0},
            {_time: 2024-07-31T22:00:00Z, _field: "import_wh", _value: 2400.0},
            {_time: 2024-07-31T22:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-07-31T22:00:00Z, _field: "self_consumption_ratio", _value: 0.92},
            {_time: 2024-07-31T22:00:00Z, _field: "ev_solar_ratio", _value: 0.84},
            {_time: 2024-08-31T22:00:00Z, _field: "production_wh", _value: 9000.0},
            {_time: 2024-08-31T22:00:00Z, _field: "export_wh", _value: 810.0},
            {_time: 2024-08-31T22:00:00Z, _field: "ev_wh", _value: 4500.0},
            {_time: 2024-08-31T22:00:00Z, _field: "ev_grid_wh", _value: 810.0},
            {_time: 2024-08-31T22:00:00Z, _field: "ev_solar_wh", _value: 3690.0},
            {_time: 2024-08-31T22:00:00Z, _field: "import_wh", _value: 2700.0},
            {_time: 2024-08-31T22:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-08-31T22:00:00Z, _field: "self_consumption_ratio", _value: 0.91},
            {_time: 2024-08-31T22:00:00Z, _field: "ev_solar_ratio", _value: 0.82},
            {_time: 2024-09-30T22:00:00Z, _field: "production_wh", _value: 10000.0},
            {_time: 2024-09-30T22:00:00Z, _field: "export_wh", _value: 1000.0},
            {_time: 2024-09-30T22:00:00Z, _field: "ev_wh", _value: 5000.0},
            {_time: 2024-09-30T22:00:00Z, _field: "ev_grid_wh", _value: 1000.0},
            {_time: 2024-09-30T22:00:00Z, _field: "ev_solar_wh", _value: 4000.0},
            {_time: 2024-09-30T22:00:00Z, _field: "import_wh", _value: 3000.0},
            {_time: 2024-09-30T22:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-09-30T22:00:00Z, _field: "self_consumption_ratio", _value: 0.9},
            {_time: 2024-09-30T22:00:00Z, _field: "ev_solar_ratio", _value: 0.8},
            {_time: 2024-10-31T23:00:00Z, _field: "production_wh", _value: 11000.0},
            {_time: 2024-10-31T23:00:00Z, _field: "export_wh", _value: 1210.0},
            {_time: 2024-10-31T23:00:00Z, _field: "ev_wh", _value: 5500.0},
            {_time: 2024-10-31T23:00:00Z, _field: "ev_grid_wh", _value: 1210.0},
            {_time: 2024-10-31T23:00:00Z, _field: "ev_solar_wh", _value: 4290.0},
            {_time: 2024-10-31T23:00:00Z, _field: "import_wh", _value: 3300.0},
            {_time: 2024-10-31T23:00:00Z, _field: "coverage", _value: 1.0},
            {_time: 2024-10-31T23:00:00Z, _field: "self_consumption_ratio", _value: 0.89},
            {_time: 2024-10-31T23:00:00Z, _field: "ev_solar_ratio", _value: 0.78},
            {_time: 2024-11-30T23:00:00Z, _field: "production_wh", _value: 12000.0},
            {_time: 2024-11-30T23:00:00Z, _field: "export_wh", _value: 1440.0},
            {_time: 2024-11-30T23:00:00Z, _field: "ev_wh", _value: 6000.0},
            {_time: 2024-11-30T23:00:00Z, _field: "ev_grid_wh", _value: 1440.0},
            {_time: 2024-11-30T23:00:00Z, _field: "ev_solar_wh", _value: 4560.0},
            {_time: 2024-11-30T23:00:00Z, _field: "import_wh", _value: 3600.0},
            {_time: 2024-11-30T23:00:00Z, _field: "coverage", _value: 0.9},
            {_time: 2024-11-30T23:00:00Z, _field: "self_consumption_ratio", _value: 0.88},
            {_time: 2024-11-30T23:00:00Z, _field: "ev_solar_ratio", _value: 0.76},
        ],
    )

got =
    monthly
        |> yearlySummary()
        |> keep(
            columns: [
                "_time",
                "production_wh",
                "export_wh",
                "import_wh",
                "ev_wh",
                "ev_grid_wh",
                "ev_solar_wh",
                "ev_solar_ratio",
                "self_consumption_ratio",
                "coverage",
            ],
        )

// Sums over m = 1..12 (78 = 12 * 13 / 2, 650 = sum of m*m). The ratios come from the annual sums:
// self consumption = (78000 - 6500) / 78000 = 0.9167 (the average of the monthly ratios would be
// 0.935), EV solar share = (39000 - 6500) / 39000 = 0.8333 (the average would be 0.87).
// The coverage weights each month by its real duration (leap-year February has 29 days).
want =
    array.from(
        rows: [
            {
                _time: 2023-12-31T23:00:00Z,
                production_wh: 78000.0,
                export_wh: 6500.0,
                import_wh: 23400.0,
                ev_wh: 39000.0,
                ev_grid_wh: 6500.0,
                ev_solar_wh: 32500.0,
                ev_solar_ratio: 32500.0 / 39000.0,
                self_consumption_ratio: 71500.0 / 78000.0,
                coverage: 0.9519125683060109,
            },
        ],
    )

experimental.diff(got: got, want: want) |> yield(name: "yearly_from_monthly")
