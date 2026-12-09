# Discovery findings: myenergi cloud

Discovery run on 2026-11-23 against the household's hub (one Zappi, one Harvi, no Eddi or Libbi), read-only (GET
only). Raw samples are kept outside the repository; anonymised excerpts are in
[`samples/`](samples/) (serials replaced by placeholders, timestamps shifted by a fixed offset, so
dates and times inside the samples are not real). Structure follows
`specs/001-home-energy-data-platform/contracts/discovery-findings-template.md`.

Status of each finding: **observed** (seen in the samples), **inferred** (deduced from the data,
to be confirmed in T053 against the myenergi app), **open** (not yet known).

## 1. Authentication

- **Method**: HTTP Digest authentication. Username is the **hub serial** (8 digits), password is
  the **API key** generated in the myenergi web portal (observed). Both are needed; a Zappi or
  Harvi serial does not work as username.
- **Server assignment**: the first request goes to `director.myenergi.net`, whose responses carry
  an `X_MYENERGI-asn` header naming the server that holds the hub (here an `sNN.myenergi.net`
  host). Both the director and the assigned server accepted the credentials (observed).
- **Expiry**: no expiry seen. Generating a new key in the portal invalidates the previous one
  (observed: the first key was refused, the regenerated one worked).
- **Invalid or expired key, as reported by the cloud**: HTTP **401** with a `WWW-Authenticate:
  Digest` challenge, from the director and from the assigned server (observed, wrong key tested).
  Both `curl --digest` and the discovery client see the same response.
- **Invalid or expired key, as reported by `ha-myenergi`**: **open**. Needs the integration
  running on the NAS (task T045, which provokes the failure and records how the entities
  present).

## 2. Measurements

### Live status (`/cgi-jstatus-*`, `/cgi-jstatus-Z<serial>`, `/cgi-jstatus-H<serial>`)

Power values are watts. Field names are the cloud's.

| Device | Field | Meaning | Unit | Phase breakdown |
|---|---|---|---|---|
| Zappi | `ectp1` to `ectp3` | Clamps labelled `Internal Load` (`ectt1` to `ectt3`): the Zappi's own load, i.e. EV charging | W | per phase (observed: all three carry load while charging) |
| Zappi | `ectp4` to `ectp6` | Clamps labelled `Grid` (`ectt4` to `ectt6`) | W, positive = import | per phase |
| Zappi | `grd` | Grid power, total (observed: equals the sum of `ectp4` to `ectp6`) | W | total |
| Zappi | `gen` | Generation, total | W | total |
| Zappi | `div` | Diverted (EV charging) power, total (observed: equals the sum of `ectp1` to `ectp3`) | W | total |
| Zappi | `che` | Energy added in the current charge session | kWh | total |
| Zappi | `vol`, `frq` | Voltage (0.1 V units, e.g. 2290 = 229.0 V), frequency | V/10, Hz | `vol` single value |
| Zappi | `sta`, `zmo`, `pst`, `pha`, `phaseSetting`, `mgl`, `lck`, ... | State, mode, plug state, phase configuration, limits | enumerations | none |
| Harvi | `ectp1` to `ectp3` | Clamps labelled `Generation` (`ectt1` to `ectt3`), phases given by `ect1p` to `ect3p` (1, 2, 3) | W | per phase |

Control and configuration fields (`zmo`, `mgl`, `lck`, ...) exist in the same payload; they are
not collected as measurements (FR-017).

### History (`/cgi-jday-Z<serial>-<YYYY-MM-DD>` per minute, `/cgi-jdayhour-Z<serial>-<YYYY-MM-DD>` per hour)

Response: `{"U<serial>": [row, ...]}`, one row per minute (or hour). Observed.
The history URL uses the Zappi device serial (`sno`) discovered from hub status; the hub serial
is used only for Digest authentication.

| Field | Meaning | Unit | Phase breakdown | Status |
|---|---|---|---|---|
| `imp` | Grid import | **joules per minute** | total (net across phases) | observed |
| `exp` | Grid export | joules per minute | total | observed |
| `gep` | Solar generation (positive) | joules per minute | total | inferred (daytime-only, plausible daily kWh) |
| `gen` | Generation, negative side (tiny, noise) | joules per minute | total | inferred |
| `h1b`, `h2b`, `h3b` | Energy boosted to the heater output (EV charging in boost mode) | joules per minute | total | inferred |
| `h1d`, `h2d`, `h3d` | Energy diverted to the heater output (EV charging from surplus) | joules per minute | total | inferred |
| `pect1` to `pect3` | Per-clamp positive (import) energy | joules per minute | per phase | inferred |
| `nect1` to `nect3` | Per-clamp negative (export) energy | joules per minute | per phase | inferred |
| `v1` | Voltage | V/10 | single value | observed |
| `frq` | Frequency | Hz/100 (4995 = 49.95 Hz) | single value | observed |
| `yr`, `mon`, `dom`, `dow`, `hr`, `min` | Timestamp of the row | UTC (see section 4) | none | observed |

Checks behind the "inferred" labels (one day, all minutes): `imp` minus `exp` equals the sum of
(`pect1..3` minus `nect1..3`) to within 0.5% (18.83 kWh against 18.79 kWh), so `pect`/`nect`
are the per-phase split of the grid flow. Daily `gep` totals are 0.8 kWh on a November day and
10 kWh on another, with generation only between local sunrise and sunset.

Hourly rows carry `imp`, `exp`, `gen`, `gep`, `h1b..h3b`, `h1d..h3d`; they do not carry the
per-phase fields, voltage or frequency.

## 3. What is exposed

- **Solar generation**: yes, as a total in history (`gep`) and live (`gen`), and per phase **live
  only** (Harvi `ectp1..3`). History has no per-phase generation.
- **Grid import and export**: yes. Total in history (`imp`, `exp`); per phase in history through
  `pect`/`nect` and live through Zappi `ectp4..6`.
- **EV charging**: live power `div` and per phase `ectp1..3`. History: energy through the heater
  fields only, `h1d` + `h1b` (inferred: EV load, diverted plus boosted). There is no per-phase EV
  energy in history.
- **House consumption**: **not provided directly** in either source. It has to be derived:
  consumption = import + generation - export (inferred; validate in T053). The importer omits
  this derived value when the formula is negative, while retaining the other measurements and
  recording the omitted value in the `health` bucket.
- **Harvi**: live clamps only (generation per phase). **No history** (see section 4).

## 4. History

- **Endpoints**: `/cgi-jday-Z<serial>-<date>` (minute) and `/cgi-jdayhour-Z<serial>-<date>`
  (hour); the date is mandatory (a request without one returns status `-14`).
- **Resolution**: 1 minute for every age probed; hourly is available too (observed at ages of
  1, 7, 30, 90, 365, 730, 1095 and 1825 days).
- **Earliest available date**: about **2021-02** (2,110 days before the discovery run), found
  by bisection after confirming data at 1,825 days and none at 2,190 days. This assumes there is
  no earlier island of data after a gap (inferred).
- **Harvi history**: **none**. `/cgi-jday-H<serial>-<date>` and `/cgi-jdayhour-H<serial>-<date>`
  return HTTP 200 with `{"status":"-14","statustext":""}` for every date. Per-phase generation
  history is therefore not available from the cloud.
- **Day boundary and time zone**: **UTC**. Evidence: generation starts at nearly the same
  minute on both sides of the 2026 spring daylight-saving change (05:45 on 28 March, 05:48 on 29
  March); a local-time day would shift it by an hour. Each response contains the requested UTC
  day plus the first minute of the next day (1,441 rows); that extra row duplicates the next
  day's first row and must be de-duplicated by timestamp.
- **Row layout**: rows are **sparse**. A missing field means zero (a field is omitted when its
  value is 0, e.g. no `exp` row when nothing was exported), and `hr` or `min` are omitted when 0.
  A missing row (gaps in data, e.g. 1,428 rows on one day) means no data, which is different
  from a zero. The importer must keep these two cases apart (FR-007).
- **Row counts**: usually 1,440 or 1,441. One day probed at 730 days back had 1,428 rows, so
  the cloud's own history has gaps.
- **Latency**: today's history lags the clock by about one minute (last row at 22:08 UTC at
  22:09 UTC).
- **Revision after the fact**: not seen. A complete day fetched twice a few hours apart was
  identical. Longer-term revision is **open**; the daily repair (re-reading the last 7 days)
  stays as designed.

## 5. Live refresh and rate limits

- **Refresh interval**: Zappi status values changed on 3 of 3 successive reads 10 s apart, so
  the cloud refreshes at least every 10 s. Harvi values did not change over 30 s (small values
  near zero; no conclusion on its refresh interval).
- **Rate limits**: none seen. About 80 requests across the whole discovery, at one request
  per second at most, produced no HTTP 429. The dedicated rate probe (`--rate-probe`) was not
  run, so the limit itself is **open**.
- **Safe request rate**: one request per second was accepted over a short burst. The myenergi
  forum has no official polling guidance (the API is unsupported by Customer Care); the only
  documented 429 case was a user polling every 60 s, and community practice ranges from 60 s to
  hourly. Decision: the Home Assistant polling interval (T027) is **60 s**, matching the
  per-minute history resolution. A shorter interval needs a dedicated rate probe first.

## 6. Quirks

- Units: history energies are in **joules per minute** (divide by 3,600 for Wh); live values are
  in watts. Voltage is in tenths of a volt, frequency in hundredths of a hertz in history and
  hertz live.
- History rows are sparse (zero is omitted) and a UTC day response includes one extra row.
- The Harvi has no history endpoint; `-14` is its "not available" answer, with HTTP status 200.
- `phaseSetting` on the Zappi reports `SINGLE_PHASE` while all six clamps carry values and the
  installation is three-phase; the setting describes the charge connection, not the clamp
  layout. Treat `phases` from the clamps (3), not from `phaseSetting`.
- The cloud always answers HTTP 200 for history, including errors (`status` field in the body).

## 7. Decisions in research.md: confirmed or changed

- **R1 (data source and access)**: confirmed. Digest authentication with hub serial and key, via
  the director. Per-phase values exist live only for generation, and for grid and EV partly in
  history (see section 3). History is 1 minute resolution, back to about 2021-02, with rate
  limits not yet found.
- **R3 (canonical series)**: confirmed with changes. Summaries come from the Zappi minute
  history, but energies are in joules (converted to Wh), consumption is derived, and EV energy is
  `h1d + h1b`. The Harvi contributes live data only.
- **R4 (storage)**: confirmed. Volume estimate is unchanged (history is one device).
- **R8 (gaps and health)**: confirmed. How the cloud reports a bad key (401 digest challenge) is
  known; how `ha-myenergi` reports it is still open (T045).

## 8. Spec assumptions that proved wrong or need adjusting

- Spec stories 2 and 3 assume the Harvi shows history and per-phase solar generation: **wrong**.
  The Harvi has live data only; history has solar generation as a total.
- Spec data model assumes `energy_wh` in the cloud history: the cloud gives **joules**, to be
  converted at import.
- Spec assumes house consumption is a measurement: it is **derived**.
- Spec assumes per-phase EV energy: only live per-phase EV power exists; history has EV energy as
  a total.
- Spec's "day" for the cloud history is a UTC day; local-time days are built by the Flux tasks
  (R10), which already store UTC.
- Early cloud history (observed 2021-02-13) has gep missing or far below the exports, so generation and derived consumption are not valid for these days. The importer skips both for any day where sum(exp) > 1.02 × (sum(imp) + sum(gep)). The count of skipped days is reported by backfill, and ingest_dropped records the skipped rows under history_generation.

## 9. Sample excerpts

All in [`samples/`](samples/): `status-all.json`, `status-zappi.json`, `status-harvi.json`,
`history-zappi-minute-1d.json`, `history-zappi-minute-365d.json`,
`history-zappi-hour-1d.json`, `history-zappi-hour-365d.json`, `history-harvi-minute-1d.json` and
`history-harvi-hour-1d.json` (both show the `-14` answer), and `summary.json` (request counts
and the structure found per age).
