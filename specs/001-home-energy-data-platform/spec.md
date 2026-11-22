# Feature Specification: Home Energy Data Platform

**Feature Branch**: `001-home-energy-data-platform`

**Created**: 2026-11-22

**Status**: Draft

**Input**: User description: "Build a home energy data platform that automatically collects data from our solar and EV-charging equipment, keeps the full history at home, and lets us analyse how our energy is produced, used and exported."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See live and daily energy flows (Priority: P1)

As a household member, I open a daily view and see, at fine time resolution, how much solar
power was produced, how much was imported from or exported to the grid, how much the house
consumed, and how much power the EV charger delivered, per phase where available.

**Why this priority**: Continuous collection plus a first view is the foundation. Without it,
nothing else has data to work with, and it already replaces the scattered vendor apps.

**Independent Test**: Start collection from the three device groups (EV charger, current-sensor
device, solar inverter) and open the daily view; each group shows data at a resolution of a few
minutes or better.

**Acceptance Scenarios**:

1. **Given** all devices are running and collection is active, **When** I open the daily view
   for today, **Then** I see production, grid import/export, house consumption and EV charging
   power over time, updated within a few minutes of real time.
2. **Given** a three-phase installation, **When** I look at the daily view, **Then** I can see
   values per phase where the device provides them, as well as totals.
3. **Given** it is the day after go-live, **When** I open the daily view, **Then** all three
   device groups show data.

---

### User Story 2 - Understand self-consumption and solar-powered EV charging (Priority: P2)

As a household member, I view monthly and yearly summaries of production, consumption,
self-consumption rate, grid import and export, and EV charging, including how much of the EV
charging came from solar, so I can judge whether I am really charging from solar surplus.

**Why this priority**: This answers the core "why": optimising energy use. It builds on the
collected data from Story 1.

**Independent Test**: Using a month of collected data, open the monthly view and read the
solar-powered share of EV charging without any manual calculation.

**Acceptance Scenarios**:

1. **Given** a month of history, **When** I open the monthly view, **Then** I see total
   production, consumption, self-consumption rate, import, export and EV charging energy.
2. **Given** a month with EV charging sessions, **When** I open the monthly view, **Then** I
   see how much of the EV charging energy was solar-powered, as an amount and a percentage.
3. **Given** several years of history, **When** I open the yearly view, **Then** I see the same
   figures per month and per year.

---

### User Story 3 - Trust the data: gaps and device health are visible (Priority: P2)

As a household member, I can tell at a glance whether each device and the collector are
reporting. When something stops reporting, the gap is visible in the history and the current
status shows the device as not reporting.

**Why this priority**: Long-term analysis is only valuable if missing data is never silently
mistaken for zero.

**Independent Test**: Disconnect one device (or stop the collector) for a short period; the
health view flags it and the history shows a visible gap for that period.

**Acceptance Scenarios**:

1. **Given** a device stops reporting, **When** the configured silence threshold passes,
   **Then** the health view shows that device as not reporting, with the time of its last data.
2. **Given** the collector itself was down for a period, **When** I view the history for that
   period, **Then** the gap is visible and not displayed as zero consumption or production.
3. **Given** a week of operation, **When** I review the history, **Then** every gap is
   explained by a recorded device or collector outage.

---

### User Story 4 - Import history from vendor clouds (Priority: P3)

As a household member, when the system first starts, it imports the historical data available
from the vendor clouds so my analysis begins with existing history rather than from zero.

**Why this priority**: Valuable but not required for ongoing collection; limited by what the
vendors retain.

**Independent Test**: Start the system on an empty history; after the import completes, the
dashboards show data for dates before go-live, matching the vendor apps' totals.

**Acceptance Scenarios**:

1. **Given** an empty history and valid vendor access, **When** the system starts for the
   first time, **Then** the available historical data is imported and shown in the dashboards.
2. **Given** the import is run a second time, **When** it completes, **Then** no data is
   duplicated.
3. **Given** the vendor holds history at coarser resolution than live collection, **When** the
   imported data is shown, **Then** it is clearly distinguishable as coarser history.

---

### User Story 5 - Query and export history for what-if analysis (Priority: P3)

As a household member, I can query the full history freely and export it, for example to test
"what if we added a battery?" scenarios in a spreadsheet or analysis tool.

**Why this priority**: Enables deeper analysis once the data is trusted and the main views
exist.

**Independent Test**: Select a date range and a set of measurements and export them to a
common file format; the file opens in a spreadsheet with correct values.

**Acceptance Scenarios**:

1. **Given** years of history, **When** I query a custom date range and measurements,
   **Then** I get results at the resolution I choose (raw, hourly, daily).
2. **Given** a query result, **When** I export it, **Then** I receive a file in a common
   tabular format containing the timestamps, values and units.

---

### Edge Cases

- Internet connection is down: data available locally from devices on the home network keeps
  being collected; data only available from the myenergi cloud is missing for that period and
  the gap is visible. Data missed during the outage is backfilled when the connection returns
  where the vendor still provides it.
- A device is offline, powered off, or reports obviously invalid values: the value is not
  recorded as a true zero, and the device is flagged as not reporting.
- Solar inverter produces no data at night: absence of production at night is recognised as
  normal and does not raise a health alarm.
- Clock or time-zone changes (daylight-saving transitions): daily totals remain correct and
  no hour is duplicated or lost.
- Duplicate or overlapping data from backfill and live collection: only one value per
  measurement and timestamp is retained.
- Vendor cloud credentials expire or are revoked: the affected source is flagged in the health
  view rather than failing silently.
- Storage space nears its limit: the household is made aware through the health view before
  collection is affected.
- A measurement is split across phases and a device reports only a total: totals are shown and
  missing per-phase detail is not invented.
- EV charging with partially solar-powered periods (clouds, surplus changing within a
  session): the solar share is computed from the actual flows over time, not per session
  rounded to all-or-nothing.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST automatically and continuously collect, from the three-phase EV
  charger, its current-sensor device and the three-phase solar inverter: solar production,
  grid import and export, house consumption, and EV charging power and energy, per phase where
  the device provides it.
- **FR-002**: The system MUST collect data at a resolution between a few seconds and a few
  minutes, sufficient to show daily patterns.
- **FR-003**: The system MUST store all collected data at home, on the household's own
  equipment, and keep it for many years.
- **FR-004**: The system MUST retain full-resolution recent data and MUST keep long-term
  history at progressively coarser resolution with defined retention, so that storage stays
  within the home hardware's limits while yearly analysis remains possible.
- **FR-005**: The system MUST NOT record missing data as zero; periods without data MUST be
  visible as gaps in the history.
- **FR-006**: The system MUST record when the collector or any device source was not
  reporting, so that every gap can be explained.
- **FR-007**: The system MUST provide daily, monthly and yearly views of production,
  consumption, self-consumption rate, grid import, grid export and EV charging.
- **FR-008**: The system MUST compute and display how much EV charging energy was
  solar-powered, as an amount and a percentage, for any chosen period.
- **FR-009**: The system MUST provide a health view showing, for each device group and for the
  collector, whether it is reporting and when it last reported.
- **FR-010**: The system MUST flag a device as not reporting after a configurable period of
  silence, with sensible defaults that avoid false alarms at night for solar production.
- **FR-011**: The system MUST, on first start, import the historical data available from the
  vendor clouds, and MUST do so without creating duplicates if run again.
- **FR-012**: The system MUST allow ad-hoc querying of the full history over custom date
  ranges and measurements, at selectable resolution.
- **FR-013**: The system MUST allow exporting query results in a common tabular file format
  with timestamps, values and units.
- **FR-014**: The system MUST continue collecting all locally available data when the internet
  connection is unavailable, and MUST resume cloud-based collection and backfill missed data
  where the vendor provides it once the connection returns.
- **FR-015**: The system MUST be read-only toward the equipment: it MUST NOT send any control
  command to the EV charger or the inverter.
- **FR-016**: The system MUST NOT store credentials or other secrets in the project
  repository.
- **FR-017**: The system MUST include its data in the household's existing backup so that
  history survives a hardware failure.
- **FR-018**: The system MUST display units and time zone consistently, and keep daily totals
  correct across daylight-saving changes.

### Key Entities *(include if feature involves data)*

- **Device**: A source of energy data (EV charger, current-sensor device, solar inverter).
  Attributes: name, type, phase count, last-reported time, status.
- **Measurement**: A timestamped value from a device: quantity (power, energy, voltage,
  current), phase (or total), value, unit, source (local or vendor cloud), resolution.
- **Energy Flow Summary**: Aggregated figures for a period: production, consumption,
  import, export, self-consumption rate, EV charging energy, solar-powered EV energy.
- **Charging Session**: A period of EV charging with start, end, energy delivered and the
  share of that energy that came from solar.
- **Collection Gap**: A recorded period during which a device or the collector did not report,
  with start, end and cause where known.
- **Health Status**: Current reporting state of each device and of the collector.
- **Backfill Run**: An import of vendor historical data, with source, date range covered, and
  outcome.
- **Export**: A requested extract of history with date range, measurements, resolution and
  file format.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Within one day of go-live, all three device groups (EV charger, current-sensor
  device, solar inverter) show data in the dashboards.
- **SC-002**: Over a full week of operation, 100% of gaps in the data are explained by a
  recorded device or collector outage; there are no unexplained gaps.
- **SC-003**: A household member can read the solar-powered share of last month's EV charging
  in under one minute, with no manual calculation.
- **SC-004**: When the internet connection is down, collection of locally available data
  continues with no loss; only data exclusively provided by the myenergi cloud is missing.
- **SC-005**: A device or collector outage is visible in the health view within 15 minutes of
  starting.
- **SC-006**: Daily patterns are visible at a resolution of 5 minutes or finer for at least
  the most recent several months, and daily/monthly/yearly summaries are available for the
  entire history.
- **SC-007**: After initial backfill, imported history totals match the vendor apps' totals
  within 2% for the same period.
- **SC-008**: A custom-range export of one year of daily data completes in under one minute
  and opens correctly in a spreadsheet.
- **SC-009**: A review of the repository finds no credentials or secrets.

## Assumptions

- Users are the members of one household; no multi-user access control is needed beyond
  access from the home network.
- The initial scope covers one site with one EV charger, one current-sensor device and one
  three-phase solar inverter.
- Monitoring and analysis only; control of equipment, automations and phone notifications are
  out of scope for this version.
- The platform runs on the household's existing home server under the project constitution
  (local-first, containerised, existing database and dashboard tools, backed up, network
  segmented). Specific tools are decided at planning.
- Vendor clouds provide historical data of limited depth and coarser resolution than live
  collection; backfill covers only what they still hold.
- Some data (for example certain EV charger and current-sensor values) may be available only
  through the myenergi cloud and therefore depends on internet connectivity.
- "Solar-powered" EV charging means the portion of charging energy covered by simultaneous
  solar production rather than grid import, computed from time-aligned flows.
- Silence thresholds, retention periods for full-resolution data, and the chosen downsampled
  resolutions are configurable, with defaults set at planning.
- Vendor account access (credentials) is provided by the household at deployment and is kept
  outside the repository.
