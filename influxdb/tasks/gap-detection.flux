import "array"
import "date"
import "dict"
import "generate"
import "internal/debug"
import "join"

// INCLUDE lib/gap-core.flux

// Collection gaps with their cause (data-model.md Collection Gap, research.md R8). Stateless: each
// run recomputes the last __LOOKBACK__ from the probe signals Home Assistant records every minute
// (`ha_native`, through probe-map.csv) and rewrites the gap records, keyed by their start time, so
// an open gap is updated until it closes. A gap the importer has marked `repaired` is left alone.
option task = {name: "gap-detection", every: 1m}

signalColumn = dict.fromList(
    pairs: [
        // PROBE_COLUMN_PAIRS
    ],
)

stop = date.truncate(t: now(), unit: 1m)
start = date.sub(d: __LOOKBACK__, from: stop)
missing = debug.null(type: "float") // used in row literals only (not captured by closures)

signals =
    from(bucket: "energy_raw")
        |> range(start: start, stop: stop)
        |> filter(fn: (r) => r._measurement == "ha_native" and r._field == "value")
        |> map(fn: (r) => ({r with column: dict.get(dict: signalColumn, key: r.domain + "." + r.entity_id, default: "")}))
        |> filter(fn: (r) => r.column != "")
        |> group(columns: ["column"])
        |> aggregateWindow(every: 1m, fn: last, createEmpty: true, timeSrc: "_start")
        |> keep(columns: ["_time", "_value", "column"])

// One empty row per minute (so that minutes without any signal still exist) and one empty row per
// signal before the range (so that every column exists even when a signal never reported).
grid =
    generate.from(count: int(v: (int(v: stop) - int(v: start)) / 60000000000), fn: (n) => n, start: start, stop: stop)
        |> map(fn: (r) => ({_time: r._time, column: "grid", _value: debug.null(type: "float")}))

columnAnchors =
    array.from(
        rows: [
            {_time: date.sub(d: 1m, from: start), column: "heartbeat", _value: missing},
            {_time: date.sub(d: 1m, from: start), column: "internet", _value: missing},
            {_time: date.sub(d: 1m, from: start), column: "cloud", _value: missing},
            {_time: date.sub(d: 1m, from: start), column: "access", _value: missing},
            {_time: date.sub(d: 1m, from: start), column: "zappi_seen", _value: missing},
            {_time: date.sub(d: 1m, from: start), column: "harvi_seen", _value: missing},
        ],
    )

repaired =
    union(
        tables: [
            from(bucket: "health")
                |> range(start: start)
                |> filter(fn: (r) => r._measurement == "collection_gap" and r._field == "state" and r._value == "repaired")
                |> group()
                |> keep(columns: ["_time", "device", "cause"]),
            array.from(rows: [{_time: 1970-01-01T00:00:00Z, device: "", cause: ""}]),
        ],
    )
        |> group()

union(tables: [signals, grid, columnAnchors])
    |> group()
    |> pivot(rowKey: ["_time"], columnKey: ["column"], valueColumn: "_value")
    |> filter(fn: (r) => r._time >= start)
    |> gapRecords(
        probeMinutes: __PROBE_THRESHOLD_MIN__,
        deviceMinutes: __DEVICE_THRESHOLD_MIN__,
        lastMinute: date.sub(d: 1m, from: stop),
    )
    // A gap that starts at the left edge of the window began earlier, so its start is unknown and
    // the edge moves every run: an earlier run, whose window still held the beginning, has
    // already recorded it. Without this filter every run wrote one new record for it.
    |> filter(fn: (r) => r._time > start)
    |> join.left(
        right: repaired,
        on: (l, r) => l._time == r._time and l.device == r.device and l.cause == r.cause,
        as: (l, r) => ({l with repaired: exists r._time}),
    )
    |> filter(fn: (r) => not r.repaired)
    |> map(fn: (r) => ({r with _measurement: "collection_gap"}))
    |> to(
        bucket: "health",
        tagColumns: ["device", "cause"],
        fieldFn: (r) => ({end_ms: int(v: r.end) / 1000000, minutes: r.minutes, state: r.state}),
    )
