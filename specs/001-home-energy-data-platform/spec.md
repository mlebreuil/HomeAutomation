# Feature Specification: Home Energy Data Platform

**Feature Branch**: `001-home-energy-data-platform`

**Created**: 2026-11-22

**Updated**: 2026-11-22 (first version narrowed to myenergi devices, cloud-sourced data)

**Status**: Draft

**Input**: User description: "Build a home energy data platform that automatically collects data from our solar and EV-charging equipment, keeps the full history at home, and lets us analyse how our energy is produced, used and exported." Amended: "the initial implementation only considers the myenergi devices with data pulled from the cloud; the discovery of the API is part of this first spec."

## Scope of this first version

- **In scope**: the three-phase myenergi Zappi (EV charger) and Harvi (current-sensor device),
  with all data obtained from the myenergi cloud; discovery and documentation of what the
  myenergi cloud offers; storage of history at home; dashboards, health visibility, backfill,
  query and export (read-only).
- **Out of scope for this version**: the SolarEdge inverter and any direct local access to
  devices (both deferred to a later feature); controlling the Zappi; automations; phone
  notifications.

## Clarifications

### Session 2026-11-22

- Q: How should the solar-powered share of EV charging be calculated when the house also draws grid power at the same moment? → A: Grid-based: per time slice, EV energy minus the EV's share of grid import is solar; charging with no grid import counts as 100% solar.
- Q: For how long should full-resolution data be kept before being reduced to coarser summaries? → A: Keep full-resolution data and coarser summaries for the whole history.
- Q: Who should be able to open the dashboards and exports? → A: Household members on the home network, using the shared read-only viewer account for viewing and exporting. The household operator is responsible for restricting network access to the home; this project does not configure or verify NAS/router firewall or port-forwarding rules.
- Q: How quickly should a loss of cloud access (expired or revoked) be visible in the health view? → A: Within 15 minutes, same as other outages.
- Q: Should real sample data from the API discovery be committed to the repository? → A: Only anonymised excerpts; full raw samples stay local, outside the repository.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Discover what the myenergi cloud provides (Priority: P1)

As the household's maintainer, before building collection I establish what data the myenergi
cloud actually exposes for our devices: which measurements, per which phase, at what
resolution, how far back history goes, how often it can be read, how access is authorised, and
what limits apply. The findings are recorded in the project so later work rests on facts.

**Why this priority**: Every later story depends on what the cloud can deliver. Resolution,
history depth and rate limits decide what the dashboards and backfill can promise.

**Independent Test**: Using the household's own account and devices, produce a written
findings document listing each available measurement with its resolution, per-phase
availability, history depth, refresh behaviour and limits, backed by real sample data.

**Acceptance Scenarios**:

1. **Given** valid access to the household's myenergi account, **When** discovery is
   performed, **Then** a findings document lists every measurement available for the Zappi and
   the Harvi, with units, phase breakdown and time resolution.
2. **Given** the findings, **When** I read them, **Then** they state how far back history can
   be retrieved, at what resolution for each age of data, and how frequently live values can
   be read without being refused or throttled.
3. **Given** the findings, **When** I read them, **Then** they state how access is authorised,
   what happens when it expires, and which needed measurements (for example solar generation)
   are or are not available.
4. **Given** the findings, **When** they are reviewed, **Then** every claim is backed by a
   sample of real data, with only anonymised excerpts stored in the repository and no
   credentials or personal secrets.

---

### User Story 2 - See live and daily energy flows (Priority: P1)

As a household member, I open a daily view and see, at the finest resolution the cloud
provides, grid import and export, house consumption, EV charging power and solar production,
per phase where available.

**Why this priority**: Continuous collection plus a first view is the foundation and already
replaces the scattered vendor app.

**Independent Test**: Start collection and open the daily view; the Zappi and Harvi show data
at the finest resolution identified in discovery.

**Acceptance Scenarios**:

1. **Given** the devices are running and collection is active, **When** I open the daily view
   for today, **Then** I see grid import/export, house consumption and EV charging power over
   time, updated as often as the cloud allows.
2. **Given** a three-phase installation, **When** I look at the daily view, **Then** I see
   values per phase where the cloud provides them, as well as totals.
3. **Given** it is the day after go-live, **When** I open the daily view, **Then** both the
   Zappi and the Harvi show data.

---

### User Story 3 - Understand self-consumption and solar-powered EV charging (Priority: P2)

As a household member, I view monthly and yearly summaries of production, consumption, import,
export, self-consumption rate and EV charging, including how much of the EV charging came
from solar surplus.

**Why this priority**: This answers the core "why": optimising energy use.

**Independent Test**: Using a month of collected data, open the monthly view and read the
solar-powered share of EV charging without manual calculation.

**Acceptance Scenarios**:

1. **Given** a month of history, **When** I open the monthly view, **Then** I see totals for
   production, consumption, import, export, self-consumption rate and EV charging energy.
2. **Given** a month with EV charging, **When** I open the monthly view, **Then** I see how
   much EV charging energy was solar-powered, as an amount and a percentage, according to the rule in FR-010, and the view states the basis of the calculation.
3. **Given** several years of history, **When** I open the yearly view, **Then** I see the
   same figures per month and per year.

---

### User Story 4 - Trust the data: gaps and device health are visible (Priority: P2)

As a household member, I can tell at a glance whether each device, the cloud connection and
the collector are reporting. When something stops, the gap is visible in the history and the
current status shows it.

**Why this priority**: Long-term analysis is only valuable if missing data is never mistaken
for zero.

**Independent Test**: Block the collector's access to the cloud for a short period; the
health view flags it and the history shows a visible gap.

**Acceptance Scenarios**:

1. **Given** a device stops reporting to the cloud, **When** the silence threshold passes,
   **Then** the health view shows the device as not reporting with the time of its last data.
2. **Given** the cloud or the collector was unavailable, **When** I view the history for that
   period, **Then** the gap is visible and not shown as zero.
3. **Given** a week of operation, **When** I review the history, **Then** every gap is
   explained by a recorded outage of the device, the cloud, the connection or the collector.
4. **Given** cloud access is refused (expired or revoked authorisation), **When** I open the
   health view, **Then** the problem is shown as an access problem.

---

### User Story 5 - Import history from the myenergi cloud (Priority: P3)

As a household member, when the system first starts, it imports the history the myenergi cloud
still holds, so analysis begins with existing history.

**Why this priority**: Valuable, but limited by what the cloud retains, as established in
discovery.

**Independent Test**: Start on an empty history; after the import, dashboards show data for
dates before go-live, matching the vendor app's totals.

**Acceptance Scenarios**:

1. **Given** an empty history and valid access, **When** the system starts for the first
   time, **Then** all history available from the cloud is imported and shown.
2. **Given** the import is run again, **When** it completes, **Then** nothing is duplicated.
3. **Given** the cloud history is coarser than live collection, **When** imported data is
   shown, **Then** it is distinguishable as coarser history.
4. **Given** the cloud limits how fast history can be read, **When** importing, **Then** the
   import respects those limits and completes, possibly over several hours or days.

---

### User Story 6 - Query and export history for what-if analysis (Priority: P3)

As a household member, I can query the full history and export it, for example to test "what
if we added a battery?" scenarios in a spreadsheet.

**Why this priority**: Enables deeper analysis once the data is trusted.

**Independent Test**: Select a date range and measurements and export to a common file format;
the file opens in a spreadsheet with correct values.

**Acceptance Scenarios**:

1. **Given** years of history, **When** I query a custom range and measurements, **Then** I
   get results at a resolution I choose (raw, hourly, daily).
2. **Given** a query result, **When** I export it, **Then** I receive a common tabular file
   with timestamps, values and units.

---

### Edge Cases

- Internet connection or the myenergi cloud is down: no new data can be collected during the
  outage, the gap is visible, and data is backfilled afterwards where the cloud still offers
  it.
- The cloud refuses requests because of rate limits: collection slows down and recovers
  without losing the ability to catch up, and the situation is visible in the health view.
- Cloud access expires or is revoked: the health view shows an access problem; no data is
  silently lost beyond what the cloud no longer holds.
- A device is offline or reports invalid values: values are not recorded as true zero, and
  the device is flagged.
- The cloud revises or fills in earlier values after the fact: the stored history is updated
  without duplicating data.
- Night time: absence of solar production is normal and does not raise a health alarm.
- Daylight-saving changes: daily totals stay correct, no hour is duplicated or lost.
- Cloud history is shorter than expected: the dashboards state the earliest available date.
- Storage space nears its limit: the household is warned through the health view.
- The Zappi starts and stops often when only surplus solar is available: no per-session figures
  are produced, because they would be numerous and meaningless. The solar share is computed
  per time slice from time-aligned flows and aggregated over the chosen period.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The project MUST include a documented discovery of the myenergi cloud's data
  offering for the household's devices: available measurements, units, per-phase availability,
  time resolution, history depth, read frequency limits, authorisation method and its expiry
  behaviour, and known gaps.
- **FR-002**: The discovery findings MUST be supported by real sample data. The repository MUST
  contain only anonymised excerpts (shifted timestamps, device identifiers removed); full raw
  samples MUST be kept outside the repository. No samples may contain credentials.
- **FR-003**: The system MUST automatically and continuously collect from the myenergi cloud,
  for the Zappi and the Harvi: grid import and export, house consumption, EV charging power
  and energy, and solar production, per phase where provided.
- **FR-004**: The system MUST collect at the finest resolution the cloud allows, within the
  cloud's usage limits.
- **FR-005**: The system MUST store all collected data at home and keep it for many years.
- **FR-006**: The system MUST retain full-resolution data (the finest the cloud provides),
  hourly, daily and monthly summaries for the entire history. Yearly summaries MUST be derived
  on demand from the monthly summaries; yearly summary points MUST NOT be persisted.
- **FR-007**: The system MUST NOT record missing data as zero; periods without data MUST be
  visible as gaps.
- **FR-008**: The system MUST record when the collector, the cloud connection or any device
  was not reporting, so every gap can be explained.
- **FR-009**: The system MUST provide daily, monthly and yearly views of consumption, import,
  export and EV charging, plus production and self-consumption rate. Yearly views MUST aggregate
  monthly summaries by local calendar year and recompute ratios from annual totals, not average
  monthly ratios.
- **FR-010**: The system MUST compute and display how much EV charging energy was
  solar-powered, as an amount and a percentage, for any chosen period. In each time slice, the
  grid-powered part of the EV charging energy is the EV's share of grid import (never more than
  the EV energy), and the remainder is solar-powered; charging with no grid import is
  100% solar. The views MUST state this basis.
- **FR-011**: The system MUST provide a health view showing, for each device, the cloud
  connection and the collector, whether it is reporting, when it last reported, and whether a
  problem is an access problem.
- **FR-012**: The system MUST flag a device as not reporting after a configurable period of
  silence, with defaults that avoid false alarms at night for solar production. Outages of the
  collector, the internet or the cloud, and loss of cloud access, MUST be flagged after a
  shorter configurable period (default 5 minutes).
- **FR-013**: On first start, the system MUST import all history still available from the
  myenergi cloud, MUST respect the cloud's usage limits while doing so, and MUST NOT create
  duplicates if run again.
- **FR-014**: The system MUST allow ad-hoc querying of the full history over custom ranges and
  measurements at selectable resolution.
- **FR-015**: The system MUST allow exporting query results in a common tabular file format
  with timestamps, values and units.
- **FR-016**: After a cloud or internet outage, the system MUST resume collection and backfill
  the missed period where the cloud still provides it.
- **FR-017**: The system MUST be read-only toward the equipment: it MUST NOT send any control
  command to the Zappi or the Harvi.
- **FR-018**: The system MUST NOT store credentials or other secrets in the project
  repository.
- **FR-019**: The system MUST include its data in the household's existing backup.
- **FR-020**: The system MUST display units and time zone consistently and keep daily totals
  correct across daylight-saving changes.
- **FR-021**: The dashboards, queries and exports MUST be available to household members on
  the home network through a shared read-only viewer account, and MUST NOT be reachable from
  outside the home network. The household operator is responsible for configuring and
  maintaining NAS/router firewall and port-forwarding controls that enforce this boundary;
  network-perimeter enforcement is outside this project's implementation scope. Changing data
  or settings MUST require a separate admin login.
- **FR-022**: The health view MUST show the free space of the data storage and MUST flag a
  warning when less than 15% is free (threshold configurable), so storage problems are visible
  before collection is affected.

### Key Entities *(include if feature involves data)*

- **Device**: A myenergi unit (Zappi, Harvi). Attributes: name, type, phase count,
  last-reported time, status.
- **Measurement**: A timestamped value: quantity (solar production, grid import, grid export,
  house consumption, EV charging), phase or total, value (a power in watts for live
  data, an energy in watt-hours per minute for cloud history), unit, resolution.
- **Energy Flow Summary**: Aggregated figures for a period: consumption, import, export,
  EV charging energy, solar-powered EV energy, production and self-consumption rate.
- **Collection Gap**: A period with no data, with start, end and cause (device, cloud,
  connection, access, collector).
- **Health Status**: Current reporting state of each device, the cloud connection and the
  collector.
- **Backfill Run**: An import of cloud history with date range covered and outcome.
- **Discovery Findings**: The documented description of what the cloud offers, with sample
  data.
- **Export**: A requested extract with date range, measurements, resolution and format.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Discovery findings exist and cover 100% of the measurements the myenergi cloud
  exposes for the household's devices, each with a resolution, a unit and a sample.
- **SC-002**: Within one day of go-live, the Zappi and the Harvi both show data in the
  dashboards.
- **SC-003**: Over a full week of operation, 100% of gaps are explained by a recorded outage;
  there are no unexplained gaps.
- **SC-004**: A household member can read the solar-powered share of last month's EV charging
  in under one minute, without manual calculation.
- **SC-005**: A collector, connection, cloud or cloud-access (expired or revoked) outage is
  visible in the health view within 15 minutes of starting; a device that stops reporting is
  flagged after the configured device silence period (default 15 minutes).
- **SC-006**: Daily patterns are visible at the finest resolution documented in discovery for
  the entire history available from the source, and daily/monthly/yearly summaries cover the
  entire history. For each local calendar year, annual energy totals equal the sum of its monthly
  summaries and annual ratios are recomputed from those totals.
- **SC-007**: After initial backfill, imported totals match the vendor app's totals within 2%
  for the same period.
- **SC-008**: Exporting one year of daily data completes in under one minute and opens
  correctly in a spreadsheet.
- **SC-009**: A review of the repository finds no credentials or secrets.
- **SC-010**: After a connection outage of up to a day, history is complete again for the
  outage period within a day of recovery, to the extent the cloud still holds the data.
- **SC-011**: When free space drops below the threshold, the health view shows a warning within
  1 hour.

## Assumptions

- Users are members of one household; access is intended to be from the home network through a
  shared read-only viewer account (FR-021). The household operator configures and verifies the
  NAS/router network perimeter; this project does not provision or test firewall and
  port-forwarding rules.
- First version covers one site with one Zappi and one Harvi, both three-phase.
- All data comes from the myenergi cloud; nothing is read directly from the devices on the
  local network in this version, and the SolarEdge inverter is deferred to a later feature.
- Because collection depends on the cloud, it stops during internet or cloud outages. Storage,
  dashboards and analysis remain local and keep working during outages. Local access to
  devices is a candidate for a later feature.
- Solar production is measured by a myenergi current sensor in this installation (confirmed by
  the household); discovery documents how it is exposed by the cloud. The SolarEdge inverter
  is therefore not needed for production figures in this version.
- The cloud provides history of limited depth, and resolution that may be coarser than live
  collection; backfill covers only what it still holds.
- "Solar-powered" EV charging is computed per time slice using the grid-based rule in FR-010,
  from time-aligned flows at the finest resolution available; the basis is stated in the
  views.
- Silence thresholds and downsampled resolutions are configurable, with defaults chosen at
  planning. Full-resolution data is retained for the entire history.
- Cloud access credentials are provided by the household at deployment and kept outside the
  repository. The platform runs on the home server under the project constitution; specific
  tools are decided at planning.
