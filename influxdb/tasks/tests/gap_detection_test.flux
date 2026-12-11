// INCLUDE lib/gap-core.flux
import "array"
import "experimental"
import "generate"
import "internal/debug"

// Minute n of every scenario is 2026-06-10T00:00Z + n minutes. All scenarios last 60 minutes
// (lastMinute = 00:59) and start healthy. A scenario is a function of n; the Zappi and Harvi last
// reports follow the minute unless a scenario freezes one of them.
missing = debug.null(type: "float")
epoch = (n) => float(v: int(v: 2026-06-10T00:00:00Z)) / 1000000000.0 + float(v: n) * 60.0
lastMinute = 2026-06-10T00:59:00Z

scenario = (signals) =>
    generate.from(count: 60, fn: (n) => n, start: 2026-06-10T00:00:00Z, stop: 2026-06-10T01:00:00Z)
        |> map(fn: (r) => ({r with n: r._value}))
        |> map(fn: (r) => ({_time: r._time, n: r.n}))
        |> map(fn: (r) => signals(n: r.n, t: r._time))
        |> gapRecords(probeMinutes: 5, deviceMinutes: 15, lastMinute: lastMinute)
        |> map(fn: (r) => ({r with _time: r._time}))
        |> keep(columns: ["_time", "device", "cause", "end", "minutes", "state"])

healthy = (n, t) => ({_time: t, heartbeat: 1.0, internet: 1.0, cloud: 1.0, access: 1.0, zappi_seen: epoch(n: n), harvi_seen: epoch(n: n)})

// 1. Internet down for 8 minutes (10..17) is a `connection` gap; a 4-minute outage (30..33) is
//    below the 5-minute threshold. The cloud and access probes fail while the internet is down,
//    which must not create `cloud` or `access` gaps.
connection =
    scenario(
        signals: (n, t) => {
            down = (n >= 10 and n <= 17) or (n >= 30 and n <= 33)

            base = healthy(n: n, t: t)

            return {base with internet: if down then 0.0 else 1.0, cloud: if down then 0.0 else 1.0, access: if down then 0.0 else 1.0}
        },
    )

experimental.diff(
    got: connection,
    want: array.from(
        rows: [
            {_time: 2026-06-10T00:10:00Z, device: "all", cause: "connection", end: 2026-06-10T00:18:00Z, minutes: 8, state: "closed"},
        ],
    ),
)
    |> yield(name: "connection_gap_threshold_and_priority")

// 2. No heartbeat for 10 minutes (20..29): the collector was down, every signal is missing.
collector =
    scenario(
        signals: (n, t) =>
            ({
                _time: t,
                heartbeat: if n >= 20 and n <= 29 then missing else 1.0,
                internet: if n >= 20 and n <= 29 then missing else 1.0,
                cloud: if n >= 20 and n <= 29 then missing else 1.0,
                access: if n >= 20 and n <= 29 then missing else 1.0,
                zappi_seen: epoch(n: if n >= 20 and n <= 29 then 19 else n),
                harvi_seen: epoch(n: if n >= 20 and n <= 29 then 19 else n),
            }),
    )

experimental.diff(
    got: collector,
    want: array.from(
        rows: [
            {_time: 2026-06-10T00:20:00Z, device: "all", cause: "collector", end: 2026-06-10T00:30:00Z, minutes: 10, state: "closed"},
        ],
    ),
)
    |> yield(name: "collector_gap")

// 3. The cloud is unreachable from 40 to 46 (7 minutes, `cloud`), and after that, still open at
//    the end, the cloud answers but access is refused from 50 (`access`, open). The access signal
//    also fails during the cloud outage, which is the cloud's cause.
cloudAccess =
    scenario(
        signals: (n, t) => {
            base = healthy(n: n, t: t)

            return {base with cloud: if n >= 40 and n <= 46 then 0.0 else 1.0, access: if (n >= 40 and n <= 46) or n >= 50 then 0.0 else 1.0}
        },
    )

experimental.diff(
    got: cloudAccess,
    want: array.from(
        rows: [
            {_time: 2026-06-10T00:40:00Z, device: "all", cause: "cloud", end: 2026-06-10T00:47:00Z, minutes: 7, state: "closed"},
            {_time: 2026-06-10T00:50:00Z, device: "all", cause: "access", end: 2026-06-10T01:00:00Z, minutes: 10, state: "open"},
        ],
    ),
)
    |> yield(name: "cloud_and_access_gaps")

// 4. The Zappi stops reporting after minute 10 while everything else works: a `device` gap that
//    starts when it missed its reports (minute 12, more than two minutes after its last report)
//    and is flagged once it lasts 15 minutes. The Harvi stops after minute 45 and has only 13
//    stale minutes left in the scenario: below the threshold, no gap. A solar device that keeps
//    reporting 0 W at night has a fresh last-seen time and never appears here.
device =
    scenario(
        signals: (n, t) => {
            base = healthy(n: n, t: t)

            return {base with zappi_seen: if n > 10 then epoch(n: 10) else epoch(n: n), harvi_seen: if n > 45 then epoch(n: 45) else epoch(n: n)}
        },
    )

experimental.diff(
    got: device,
    want: array.from(
        rows: [
            {_time: 2026-06-10T00:12:00Z, device: "zappi", cause: "device", end: 2026-06-10T01:00:00Z, minutes: 48, state: "open"},
        ],
    ),
)
    |> yield(name: "device_silence_threshold")
