import "array"

option task = {name: "normalise-live", every: 1m}

entityMap = array.from(rows: [
    // ENTITY_MAP_ROWS
])

raw =
    from(bucket: "energy_raw")
    |> range(start: -2m)
    |> filter(fn: (r) => r._measurement == "ha_native" and r._field == "value" and r.domain == "sensor")
    |> map(fn: (r) => ({r with entity_id: r.domain + "." + r.entity_id}))
    |> keep(columns: ["_time", "_value", "entity_id"])

join(tables: {ha: raw, mapping: entityMap}, on: ["entity_id"], method: "inner")
    |> map(fn: (r) => ({r with _measurement: "myenergi_live", source: "live"}))
    |> to(
        bucket: "energy_raw",
        tagColumns: ["device", "quantity", "phase", "source"],
        fieldFn: (r) => ({power_w: r._value, resolution: "live"}),
    )
