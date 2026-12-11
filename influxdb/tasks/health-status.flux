import "array"
import "date"
import "dict"
import "internal/debug"

// Current health per component (data-model.md Health Status): collector, cloud, zappi, harvi and
// storage, written to `health` every minute from the probe signals Home Assistant records
// (`ha_native`, through probe-map.csv). Thresholds are the same as for gap detection: probe-based
// causes after __PROBE_THRESHOLD_MIN__ minutes, device silence after __DEVICE_THRESHOLD_MIN__ minutes.
option task = {name: "health-status", every: 1m}

signalColumn = dict.fromList(
    pairs: [
        // PROBE_COLUMN_PAIRS
    ],
)

probeSeconds = __PROBE_THRESHOLD_MIN__ * 60
deviceSeconds = __DEVICE_THRESHOLD_MIN__ * 60
storageWarnPercent = __STORAGE_WARN_PERCENT__.0
nowTime = date.truncate(t: now(), unit: 1m)
nowSeconds = int(v: nowTime) / 1000000000
neverSeen = 1970-01-01T00:00:00Z

// Samples of one probe signal over the last `minutes` minutes (an anchor row at the epoch with
// value -1.0 stands for "no data" so the result is never empty).
samples = (column, minutes) =>
    union(
        tables: [
            from(bucket: "energy_raw")
                |> range(start: date.sub(d: duration(v: string(v: minutes) + "m"), from: nowTime))
                |> filter(fn: (r) => r._measurement == "ha_native" and r._field == "value")
                |> filter(fn: (r) => dict.get(dict: signalColumn, key: r.domain + "." + r.entity_id, default: "") == column)
                |> group()
                |> keep(columns: ["_time", "_value"]),
            array.from(rows: [{_time: neverSeen, _value: -1.0}]),
        ],
    )
        |> group()

latest = (column) =>
    samples(column: column, minutes: 30)
        |> sort(columns: ["_time"])
        |> last()
        |> findRecord(fn: (key) => true, idx: 0)

// Highest value over the probe threshold window: below 0.5 means the probe failed throughout.
best = (column) =>
    samples(column: column, minutes: __PROBE_THRESHOLD_MIN__)
        |> max()
        |> findRecord(fn: (key) => true, idx: 0)

heartbeat = latest(column: "heartbeat")
storage = latest(column: "storage_free")
zappiSeen = latest(column: "zappi_seen")
harviSeen = latest(column: "harvi_seen")
internet = best(column: "internet")
cloudProbe = best(column: "cloud")
access = best(column: "access")

collectorState =
    if heartbeat._value < 0.0 then
        "unknown"
    else if nowSeconds - int(v: heartbeat._time) / 1000000000 > probeSeconds then
        "silent"
    else
        "reporting"

// Everything else depends on the collector: without a recent heartbeat the probes are stale.
cloudState =
    if collectorState != "reporting" or internet._value < 0.0 or cloudProbe._value < 0.0 or access._value < 0.0 then
        "unknown"
    else if internet._value < 0.5 or cloudProbe._value < 0.5 then
        "silent"
    else if access._value < 0.5 then
        "access_problem"
    else
        "reporting"

deviceState = (seen) =>
    if cloudState == "unknown" then
        "unknown"
    else if cloudState == "access_problem" then
        "access_problem"
    else if cloudState == "silent" then
        "silent"
    else if seen._value < 0.0 then
        "unknown"
    else if nowSeconds - int(v: seen._value) > deviceSeconds then
        "silent"
    else
        "reporting"

nullFloat = debug.null(type: "float")

array.from(
    rows: [
        {
            _time: nowTime,
            _measurement: "health_status",
            component: "collector",
            state: collectorState,
            last_seen: if heartbeat._value < 0.0 then 0 else int(v: heartbeat._time) / 1000000000,
            free_percent: nullFloat,
            warning: false,
        },
        {
            _time: nowTime,
            _measurement: "health_status",
            component: "cloud",
            state: cloudState,
            last_seen: if cloudState == "reporting" then nowSeconds else 0,
            free_percent: nullFloat,
            warning: false,
        },
        {
            _time: nowTime,
            _measurement: "health_status",
            component: "zappi",
            state: deviceState(seen: zappiSeen),
            last_seen: if zappiSeen._value < 0.0 then 0 else int(v: zappiSeen._value),
            free_percent: nullFloat,
            warning: false,
        },
        {
            _time: nowTime,
            _measurement: "health_status",
            component: "harvi",
            state: deviceState(seen: harviSeen),
            last_seen: if harviSeen._value < 0.0 then 0 else int(v: harviSeen._value),
            free_percent: nullFloat,
            warning: false,
        },
        {
            _time: nowTime,
            _measurement: "health_status",
            component: "storage",
            state:
                if storage._value < 0.0 then
                    "unknown"
                else if nowSeconds - int(v: storage._time) / 1000000000 > deviceSeconds then
                    "silent"
                else
                    "reporting",
            last_seen: if storage._value < 0.0 then 0 else int(v: storage._time) / 1000000000,
            free_percent: if storage._value < 0.0 then nullFloat else storage._value,
            warning: if storage._value < 0.0 then false else storage._value < storageWarnPercent,
        },
    ],
)
    |> to(
        bucket: "health",
        tagColumns: ["component"],
        fieldFn: (r) => ({state: r.state, last_seen: r.last_seen, free_percent: r.free_percent, warning: r.warning}),
    )
