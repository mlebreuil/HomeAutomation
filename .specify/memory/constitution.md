# HomeAutomation Constitution

## Core Principles

### I. Local-First & Offline-Capable
Core automations (lighting, heating, security, safety) MUST run on local hardware and MUST keep
working when the internet is unavailable. Cloud services MAY be used for optional enhancements
only, and each cloud dependency MUST have a documented local fallback or be explicitly marked
non-essential.
Rationale: a house that stops working when the ISP or a vendor goes down is a liability.

### II. Safe Failure & Manual Override (NON-NEGOTIABLE)
Every automation MUST fail to a safe state and MUST be overridable by a physical control or a
manual action. Automations MUST NOT disable, bypass, or delay safety devices (smoke/CO/water
alarms, heating limits, door locks' manual keys). Actuators that can cause harm or damage
(heaters, valves, locks, garage doors) MUST define their behavior on lost connectivity, restart,
and invalid sensor data.
Rationale: automation errors have physical consequences.

### III. Declarative, Version-Controlled Configuration
All configuration, automations, and device definitions MUST live in this repository as
reviewable text. Changes made only through a UI or on a device are not considered deployed until
exported and committed. Secrets MUST NOT be committed (see Safety & Security Constraints).
Rationale: reproducibility, rollback, and the ability to rebuild the system from scratch.

### IV. Test & Validate Before Deploy
Every automation change MUST pass configuration validation before deployment. Automations with
non-trivial logic (conditions, timers, multi-device interaction) MUST have a test or a documented
dry-run/simulation procedure. Changes affecting Principle II devices MUST be verified manually
after deployment.
Rationale: bugs surface at 3 a.m. in a real home, not in a CI log.

### V. Simplicity & Observability
Prefer the simplest automation that meets the need (YAGNI); new devices, integrations, or
dependencies MUST be justified by a concrete use case. Automations MUST log meaningful
decisions and failures so that "why did this happen?" can be answered from logs or history.
Rationale: a system the household cannot understand or debug will be abandoned.

### VI. Maintained Integrations Over Custom Code
Functionality MUST be provided by actively maintained integrations before any custom code is
written. The approved integrations are: `ha-myenergi` (myenergi devices), the SolarEdge Modbus
integration (solar inverter), and Home Assistant's built-in InfluxDB integration (history
export). Custom components, scripts, or services MUST only be added when no maintained
integration meets the need, and the change description MUST state why.
Rationale: custom code is a long-term maintenance burden for a household-scale project.

## Platform & Technology Constraints

- **Host**: a Synology DS725+ NAS. All workloads MUST run as Docker containers through
  Container Manager.
- **Base components**: Home Assistant, an InfluxDB container, and a Grafana container.
  Additional services MUST be justified under Principle V.
- **Compose**: every container MUST be defined in a Compose file stored in this repository;
  containers MUST NOT be created by hand outside those files.
- **Images**: image tags MUST be stable and pinned to a specific version; `latest` MUST NOT be
  used. Upgrades MUST be deliberate, reviewed changes.
- **Privileges**: privileged containers MUST NOT be used. Any host device, capability, or
  network-mode exception MUST be minimal and justified in the change description.
- **Resources**: services MUST respect the NAS's CPU, RAM, and disk limits. Resource limits
  SHOULD be set per container. Time-series data in InfluxDB MUST have defined retention and
  downsampling policies.
- **Persistence & backup**: all persistent data MUST reside on mapped volumes that are covered
  by the Synology backup. Data stored only inside a container's writable layer is not permitted.

## Safety & Security Constraints

- Secrets (tokens, passwords, API keys, certificates) MUST be stored outside version control
  and referenced by name; none may appear in commits.
- Network-exposed services MUST require authentication and SHOULD NOT be reachable from the
  internet without a VPN or equivalent authenticated tunnel.
- IoT devices SHOULD be isolated on a separate network segment from personal computers.
- Presence, camera, and microphone data MUST stay local unless the user explicitly opts in.
- Device firmware and integrations SHOULD be reviewed for updates at least quarterly.

## Development Workflow & Quality Gates

- Work is specified with Spec Kit (spec → plan → tasks → implement); features MUST have a spec
  before implementation.
- Changes MUST be made on a branch and merged via review; the review MUST check compliance with
  this constitution.
- A change MUST NOT be merged if configuration validation fails.
- Every change touching Principle II devices MUST include a rollback note in its description.
- Documentation (device inventory, automation intent) MUST be updated in the same change.

## Governance

This constitution supersedes other practices in this repository. Amendments MUST be made by
pull request that updates this file, includes a Sync Impact Report, states the version bump
rationale, and notes any migration needed for existing automations.

Versioning follows semantic versioning: MAJOR for backward-incompatible principle removals or
redefinitions; MINOR for new principles/sections or materially expanded guidance; PATCH for
clarifications and wording fixes.

Compliance MUST be verified in every review; deviations MUST be justified in writing in the
change description. The principles SHOULD be reviewed at least once a year.

**Version**: 1.1.0 | **Ratified**: 2026-11-22 | **Last Amended**: 2026-11-22
