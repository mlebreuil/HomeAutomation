import "array"
import "testing"

testcase normalise_live_maps_only_known_serial_free_helpers {
    raw = array.from(
        rows: [
            {
                _time: 2026-01-01T00:00:00Z,
                _value: 125.0,
                domain: "sensor",
                entity_id: "myenergi_helper_grid_import",
            },
            {
                _time: 2026-01-01T00:00:00Z,
                _value: 40.0,
                domain: "sensor",
                entity_id: "myenergi_helper_harvi_generation_phase_1",
            },
            {
                _time: 2026-01-01T00:00:00Z,
                _value: 12.0,
                domain: "sensor",
                entity_id: "zappi_device_serial_number",
            },
        ],
    )
        |> map(fn: (r) => ({r with entity_id: r.domain + "." + r.entity_id}))

    entityMap = array.from(
        rows: [
            {
                entity_id: "sensor.myenergi_helper_grid_import",
                device: "zappi",
                quantity: "grid_import",
                phase: "total",
            },
            {
                entity_id: "sensor.myenergi_helper_harvi_generation_phase_1",
                device: "harvi",
                quantity: "generation",
                phase: "1",
            },
        ],
    )

    got =
        join(tables: {ha: raw, mapping: entityMap}, on: ["entity_id"], method: "inner")
            |> map(
                fn: (r) =>
                    ({
                        _time: r._time,
                        _measurement: "myenergi_live",
                        _field: "power_w",
                        _value: r._value,
                        device: r.device,
                        quantity: r.quantity,
                        phase: r.phase,
                        source: "live",
                        resolution: "live",
                    }),
            )

    want = array.from(
        rows: [
            {
                _time: 2026-01-01T00:00:00Z,
                _measurement: "myenergi_live",
                _field: "power_w",
                _value: 125.0,
                device: "zappi",
                quantity: "grid_import",
                phase: "total",
                source: "live",
                resolution: "live",
            },
            {
                _time: 2026-01-01T00:00:00Z,
                _measurement: "myenergi_live",
                _field: "power_w",
                _value: 40.0,
                device: "harvi",
                quantity: "generation",
                phase: "1",
                source: "live",
                resolution: "live",
            },
        ],
    )

    testing.diff(got: got, want: want)
}
