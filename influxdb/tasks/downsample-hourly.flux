import "date"
import "timezone"

// INCLUDE lib/summary-core.flux

// Hour summaries from the per-minute cloud records (data-model.md Energy Flow Summary).
// Recomputes the recent windows on every run, so periods filled later by the repair are updated.
option location = timezone.location(name: "__TZ__")
option task = {name: "downsample-hourly", every: 1h, offset: 5m}

rangeStart = date.truncate(t: __RANGE_START__, unit: 1h)

minuteRecords(start: rangeStart, stop: __RANGE_STOP__)
    |> summarise(every: 1h)
    |> writeSummary(bucket: "energy_hourly", period: "hour")
