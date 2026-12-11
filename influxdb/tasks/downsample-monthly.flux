import "date"
import "timezone"

// INCLUDE lib/summary-core.flux

// Month summaries from the per-minute cloud records (data-model.md Energy Flow Summary).
// Recomputes the recent windows on every run, so periods filled later by the repair are updated.
option location = timezone.location(name: "__TZ__")
option task = {name: "downsample-monthly", every: 6h, offset: 9m}

rangeStart = date.truncate(t: __RANGE_START__, unit: 1mo)

minuteRecords(start: rangeStart, stop: __RANGE_STOP__)
    |> summarise(every: 1mo)
    |> writeSummary(bucket: "energy_monthly", period: "month")
