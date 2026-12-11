import "date"
import "timezone"

// INCLUDE lib/summary-core.flux

// Day summaries from the per-minute cloud records (data-model.md Energy Flow Summary).
// Recomputes the recent windows on every run, so periods filled later by the repair are updated.
option location = timezone.location(name: "__TZ__")
option task = {name: "downsample-daily", every: 1h, offset: 7m}

rangeStart = date.truncate(t: __RANGE_START__, unit: 1d)

minuteRecords(start: rangeStart, stop: __RANGE_STOP__)
    |> summarise(every: 1d)
    |> writeSummary(bucket: "energy_daily", period: "day")
