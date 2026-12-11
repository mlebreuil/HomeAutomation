#!/usr/bin/env python3
"""Generates the Grafana dashboards that embed Flux shared with the tasks.

Writes grafana/dashboards/{health-gaps,monthly-yearly,daily-energy,explore-export}.json. The queries of
"Monthly & yearly" and "Explore & export" reuse influxdb/tasks/lib/yearly-core.flux and
influxdb/tasks/export-query.flux, so the yearly maths and the export columns have one source.
Usage: TZ=Europe/Paris scripts/build-dashboards.py   (the time zone defines local months/years)
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TZ = os.environ.get("TZ") or "Europe/Paris"
DS = {"type": "influxdb", "uid": "influxdb"}


def imports_and_body(source: str) -> tuple[list[str], str]:
    imports = [ln for ln in source.splitlines() if ln.startswith("import ")]
    body = "\n".join(ln for ln in source.splitlines() if not ln.startswith("import "))
    return imports, body


def flux(*parts: str) -> str:
    """Join Flux snippets, hoisting imports to the top."""
    imports: list[str] = []
    bodies = []
    for part in parts:
        found, body = imports_and_body(part)
        for item in found:
            if item not in imports:
                imports.append(item)
        bodies.append(body.strip())
    return "\n".join(imports) + "\n\n" + "\n\n".join(bodies) + "\n"


def target(query: str, ref: str = "A") -> dict:
    return {"datasource": DS, "query": query, "queryType": "flux", "refId": ref}


def panel(pid, title, kind, x, y, w, h, queries, unit=None, description="", options=None, defaults=None, overrides=None):
    d = {"color": {"mode": "palette-classic"}, "custom": {"spanNulls": False}}
    if unit:
        d["unit"] = unit
    d.update(defaults or {})
    return {
        "id": pid,
        "type": kind,
        "title": title,
        "description": description,
        "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "fieldConfig": {"defaults": d, "overrides": overrides or []},
        "options": options or {},
        "targets": [target(q, chr(65 + i)) for i, q in enumerate(queries)],
    }


def dashboard(uid, title, panels, templating=None, time=("now-30d", "now"), tags=None, links=None):
    return {
        "annotations": {"list": []},
        "editable": False,
        "graphTooltip": 1,
        "id": None,
        "links": links or [],
        "panels": panels,
        "refresh": "",
        "schemaVersion": 39,
        "tags": tags or ["energy"],
        "templating": {"list": templating or []},
        "time": {"from": time[0], "to": time[1]},
        "timezone": "browser",
        "title": title,
        "uid": uid,
        "version": 1,
    }


def write(name: str, data: dict) -> None:
    (ROOT / "grafana" / "dashboards" / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")


def text(pid, title, x, y, w, h, content):
    return {"id": pid, "type": "text", "title": title, "gridPos": {"x": x, "y": y, "w": w, "h": h},
            "options": {"mode": "markdown", "content": content}}  # fmt: skip


# ---------------------------------------------------------------- Health & gaps
STATE_MAP = [{"type": "value", "options": {
    "reporting": {"text": "reporting", "color": "green"},
    "silent": {"text": "silent", "color": "red"},
    "access_problem": {"text": "access problem", "color": "red"},
    "unknown": {"text": "unknown", "color": "yellow"},
    "open": {"text": "open", "color": "red"},
    "closed": {"text": "closed", "color": "orange"},
    "repaired": {"text": "repaired", "color": "blue"},
}}]  # fmt: skip

status_q = """from(bucket: "health")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "health_status" and (r._field == "state" or r._field == "last_seen"))
  |> last()
  |> pivot(rowKey: ["component"], columnKey: ["_field"], valueColumn: "_value")
  |> map(fn: (r) => ({component: r.component, state: r.state, last_seen: if r.last_seen > 0 then r.last_seen * 1000 else 0}))
  |> group()
  |> sort(columns: ["component"])"""

storage_q = """from(bucket: "health")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "health_status" and r.component == "storage" and r._field == "free_percent")
  |> last()"""

gaps_q = """from(bucket: "health")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "collection_gap")
  |> pivot(rowKey: ["_time", "device", "cause"], columnKey: ["_field"], valueColumn: "_value")
  |> map(fn: (r) => ({start: r._time, end: r.end_ms, cause: r.cause, device: r.device, minutes: r.minutes, state: r.state}))
  |> group()
  |> sort(columns: ["start"], desc: true)"""

series_q = """from(bucket: "energy_raw")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "myenergi_live" and r._field == "power_w" and r.quantity == "grid_import" and r.phase == "total")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: true)"""

ISO = {"unit": "dateTimeAsIso"}
health = dashboard(
    "health-gaps",
    "Health & gaps",
    [
        panel(1, "Component state", "table", 0, 0, 12, 7, [status_q],
              description="Current state of the collector, the myenergi cloud, both devices and the storage; last report time per component.",
              defaults={"mappings": STATE_MAP, "custom": {"cellOptions": {"type": "color-text"}}},
              overrides=[{"matcher": {"id": "byName", "options": "last_seen"},
                          "properties": [{"id": "unit", "value": "dateTimeAsIso"}, {"id": "displayName", "value": "last reported"}]},
                         {"matcher": {"id": "byName", "options": "state"},
                          "properties": [{"id": "custom.cellOptions", "value": {"type": "color-text"}}]}]),  # fmt: skip
        panel(2, "Free space (data volume)", "gauge", 12, 0, 6, 7, [storage_q], unit="percent",
              description="Free space of the NAS data volume. Warning below 15% (FR-022).",
              options={"reduceOptions": {"calcs": ["lastNotNull"], "values": False}, "showThresholdMarkers": True},
              defaults={"min": 0, "max": 100, "color": {"mode": "thresholds"},
                        "thresholds": {"mode": "absolute", "steps": [{"color": "red", "value": None}, {"color": "green", "value": 15}]}}),  # fmt: skip
        panel(3, "Free space warning", "stat", 18, 0, 6, 7,
              [storage_q.replace("|> last()", "|> last()\n  |> map(fn: (r) => ({r with _value: if r._value < 15.0 then 0 else 1}))")],
              description="Shows LOW when the free space is below the 15% warning threshold.",
              options={"reduceOptions": {"calcs": ["lastNotNull"], "values": False}, "colorMode": "background", "textMode": "value"},
              defaults={"mappings": [{"type": "value", "options": {"0": {"text": "LOW", "color": "red"}, "1": {"text": "OK", "color": "green"}}}],
                        "color": {"mode": "thresholds"}, "thresholds": {"mode": "absolute", "steps": [{"color": "red", "value": None}]}}),  # fmt: skip
        panel(4, "Gaps and their causes", "table", 0, 7, 24, 9, [gaps_q],
              description="Collection gaps with cause (collector, connection, cloud, access, device). Repaired gaps (filled from the cloud history) are shown in blue; the live view still shows them as gaps.",
              defaults={"mappings": STATE_MAP},
              overrides=[{"matcher": {"id": "byName", "options": "end"}, "properties": [{"id": "unit", "value": "dateTimeAsIso"}]},
                         {"matcher": {"id": "byName", "options": "state"},
                          "properties": [{"id": "custom.cellOptions", "value": {"type": "color-text"}}]}]),  # fmt: skip
        panel(5, "Grid import (live): a missing period is a gap, never zero", "timeseries", 0, 16, 24, 8, [series_q], unit="watt",
              description="Missing data is drawn as a break in the line (FR-007).",
              defaults={"custom": {"spanNulls": False, "drawStyle": "line", "showPoints": "never"}}),  # fmt: skip
    ],
    time=("now-24h", "now"),
    tags=["energy", "health"],
)
write("health-gaps", health)

# ---------------------------------------------------------------- Monthly & yearly
yearly_core = (ROOT / "influxdb/tasks/lib/yearly-core.flux").read_text()
loc = f'import "timezone"\n\noption location = timezone.location(name: "{TZ}")'

MONTHLY = 'from(bucket: "energy_monthly")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == "energy_summary" and r.period == "month"'


def monthly(fields: list[str], scale: str = "/ 1000.0", extra: str = "") -> str:
    cond = " or ".join(f'r._field == "{f}"' for f in fields)
    q = f"{MONTHLY} and ({cond}))"
    if scale:
        q += f"\n  |> map(fn: (r) => ({{r with _value: r._value {scale}}}))"
    return q + extra


BARS = {"custom": {"drawStyle": "bars", "fillOpacity": 70, "spanNulls": False, "lineWidth": 1}}
LEGEND = {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}}

yearly_q = flux(
    loc,
    yearly_core,
    'from(bucket: "energy_monthly")\n  |> range(start: 2000-01-01T00:00:00Z)\n'
    '  |> filter(fn: (r) => r._measurement == "energy_summary" and r.period == "month")\n'
    "  |> yearlySummary()\n"
    '  |> map(fn: (r) => ({year: string(v: date.year(t: r._time)), production_kwh: r.production_wh / 1000.0, consumption_kwh: r.consumption_wh / 1000.0,'
    " import_kwh: r.import_wh / 1000.0, export_kwh: r.export_wh / 1000.0, self_consumption: r.self_consumption_ratio,"
    " ev_kwh: r.ev_wh / 1000.0, ev_solar_kwh: r.ev_solar_wh / 1000.0, ev_solar_share: r.ev_solar_ratio, coverage: r.coverage}))\n"
    "  |> group()",
)
yearly_q = yearly_q.replace('import "timezone"', 'import "date"\nimport "timezone"', 1)

last_month_q = (
    f"{MONTHLY} and r._field == \"ev_solar_ratio\")\n"
    "  |> group()\n  |> sort(columns: [\"_time\"])\n  |> tail(n: 2)\n  |> first()"
).replace("v.timeRangeStart", "-70d").replace("v.timeRangeStop", "now()")

last_month_self_q = last_month_q.replace("ev_solar_ratio", "self_consumption_ratio")

# Self-consumption over the selected period: (production - export) / production from the summed
# monthly energies (never an average of the monthly ratios); empty when there is no production.
period_self_q = (
    f'{MONTHLY} and (r._field == "production_wh" or r._field == "export_wh"))\n'
    "  |> group()\n"
    "  |> reduce(\n"
    "    identity: {production: 0.0, export: 0.0},\n"
    "    fn: (r, accumulator) => ({\n"
    '      production: accumulator.production + (if r._field == "production_wh" then r._value else 0.0),\n'
    '      export: accumulator.export + (if r._field == "export_wh" then r._value else 0.0),\n'
    "    }),\n"
    "  )\n"
    "  |> filter(fn: (r) => r.production > 0.0)\n"
    "  |> map(fn: (r) => ({_time: now(), _value: (r.production - r.export) / r.production}))"
)

earliest_q = (
    'from(bucket: "energy_monthly")\n  |> range(start: 2000-01-01T00:00:00Z)\n'
    '  |> filter(fn: (r) => r._measurement == "energy_summary" and r._field == "coverage")\n'
    "  |> group()\n  |> first()\n  |> map(fn: (r) => ({_time: r._time, _value: int(v: r._time) / 1000000}))"
)
resolution_q = (
    'from(bucket: "energy_raw")\n  |> range(start: -30d)\n  |> filter(fn: (r) => r._field == "resolution")\n'
    '  |> map(fn: (r) => ({r with resolution: r._value, points: 1}))\n'
    '  |> group(columns: ["_measurement", "resolution"])\n  |> sum(column: "points")\n'
    '  |> group()\n  |> rename(columns: {_measurement: "source"})\n'
    '  |> keep(columns: ["source", "resolution", "points"])'
)

basis = (
    "**Calculation basis.** Monthly figures are computed from the per-minute cloud records in local time "
    f"({TZ}). `EV from the grid` is, minute by minute, the smaller of the EV energy and the grid import; "
    "the rest of the EV energy is *solar-powered*. Ratios of a period are computed from that period's summed "
    "energies. **Yearly figures** sum the monthly energies of the local calendar year and recompute the ratios "
    "from the annual sums (never an average of monthly ratios); yearly coverage is weighted by each month's "
    "length. Imported history is per-minute cloud data (`resolution` = `minute`); live data (`live`) is only used "
    "for the live view. House consumption is derived (import + generation - export)."
)

monthly_dash = dashboard(
    "monthly-yearly",
    "Monthly & yearly",
    [
        panel(1, "Solar-powered share of EV charging (last full month)", "stat", 0, 0, 6, 5, [last_month_q], unit="percentunit",
              description="Share of the EV energy of the last full month that came from solar (SC-004).",
              options={"reduceOptions": {"calcs": ["lastNotNull"], "values": False}}),  # fmt: skip
        panel(10, "Self-consumption rate (last full month)", "stat", 6, 0, 6, 5, [last_month_self_q], unit="percentunit",
              description="Share of the solar production of the last full month that was used at home: (production - export) / production.",
              options={"reduceOptions": {"calcs": ["lastNotNull"], "values": False}}),  # fmt: skip
        panel(11, "Self-consumption rate (selected period)", "stat", 12, 0, 6, 5, [period_self_q], unit="percentunit",
              description="(production - export) / production over the whole months that start inside the selected time range (a month that began before the range starts is left out), computed from the summed monthly energies, not by averaging the monthly rates. Change the range at the top right.",
              options={"reduceOptions": {"calcs": ["lastNotNull"], "values": False}}),  # fmt: skip
        panel(2, "Earliest available date", "stat", 18, 0, 6, 5, [earliest_q], unit="dateTimeAsIso",
              description="Start of the available history (first monthly summary).",
              options={"reduceOptions": {"calcs": ["lastNotNull"], "values": False}}),  # fmt: skip
        panel(3, "Data resolution (last 30 days)", "table", 0, 5, 24, 4, [resolution_q],
              description="Resolution of the stored records: `minute` for imported cloud history, `live` for Home Assistant data."),
        panel(4, "Production, consumption, import and export per month", "timeseries", 0, 9, 12, 9,
              [monthly(["production_wh", "consumption_wh", "import_wh", "export_wh"])], unit="kwatth",
              options=LEGEND, defaults=BARS),
        panel(5, "Self-consumption rate per month", "timeseries", 12, 9, 12, 9,
              [monthly(["self_consumption_ratio"], scale="")], unit="percentunit", options=LEGEND, defaults=BARS),
        panel(6, "EV energy per month: solar and grid", "timeseries", 0, 18, 12, 9,
              [monthly(["ev_solar_wh", "ev_grid_wh"])], unit="kwatth", options=LEGEND,
              defaults={**BARS, "custom": {**BARS["custom"], "stacking": {"mode": "normal"}}}),
        panel(7, "Solar-powered EV share per month", "timeseries", 12, 18, 12, 9,
              [monthly(["ev_solar_ratio"], scale="")], unit="percentunit", options=LEGEND, defaults=BARS),
        panel(8, "Yearly summary", "table", 0, 27, 24, 7, [yearly_q],
              description="Derived from the monthly summaries at query time; ratios recomputed from annual sums.",
              defaults={"decimals": 2}),
        text(9, "How these figures are calculated", 0, 34, 24, 5, basis),
    ],
    time=("now-3y", "now"),
    tags=["energy", "monthly"],
)
write("monthly-yearly", monthly_dash)

# ---------------------------------------------------------------- Daily energy
DAILY = 'from(bucket: "energy_daily")\n  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)\n  |> filter(fn: (r) => r._measurement == "energy_summary" and r.period == "day"'


def daily(fields: list[str], scale: str = "/ 1000.0") -> str:
    cond = " or ".join(f'r._field == "{f}"' for f in fields)
    q = f"{DAILY} and ({cond}))"
    if scale:
        q += f"\n  |> map(fn: (r) => ({{r with _value: r._value {scale}}}))"
    return q


def today_so_far(quantity: str) -> str:
    """Energy since local midnight, integrated from the live power (a stat, kWh)."""
    return flux(
        'import "date"\n' + loc,
        'from(bucket: "energy_raw")\n  |> range(start: date.truncate(t: now(), unit: 1d))\n'
        f'  |> filter(fn: (r) => r._measurement == "myenergi_live" and r._field == "power_w" and r.quantity == "{quantity}" and r.phase == "total")\n'
        "  |> group()\n  |> integral(unit: 1h)\n"
        "  |> map(fn: (r) => ({r with _value: r._value / 1000.0}))",
    )


daily_table_q = (
    f"{DAILY} and (r._field == \"production_wh\" or r._field == \"consumption_wh\" or r._field == \"import_wh\" or r._field == \"export_wh\" "
    'or r._field == "ev_wh" or r._field == "ev_solar_wh" or r._field == "ev_grid_wh" or r._field == "self_consumption_ratio" '
    'or r._field == "ev_solar_ratio" or r._field == "coverage"))\n'
    '  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")\n'
    "  |> map(fn: (r) => ({day: r._time, production_kwh: r.production_wh / 1000.0, consumption_kwh: r.consumption_wh / 1000.0,"
    " import_kwh: r.import_wh / 1000.0, export_kwh: r.export_wh / 1000.0, self_consumption: r.self_consumption_ratio,"
    " ev_kwh: r.ev_wh / 1000.0, ev_solar_kwh: r.ev_solar_wh / 1000.0, ev_grid_kwh: r.ev_grid_wh / 1000.0,"
    " ev_solar_share: r.ev_solar_ratio, coverage: r.coverage}))\n"
    '  |> group()\n  |> sort(columns: ["day"], desc: true)'
)

STAT = {"reduceOptions": {"calcs": ["lastNotNull"], "values": False}, "colorMode": "none", "graphMode": "none"}
daily_note = (
    "**Where these figures come from.** The *today* figures add up the live power since local midnight "
    f"({TZ}); they are an estimate and show `no data` for a quantity that has not reported yet (for example "
    "solar before sunrise). The daily bars use the per-minute cloud records, summarised per local day, so a day "
    "appears once the importer has read it from the cloud (the daily `repair` job, see `docs/nas-setup.md`). "
    "`Coverage` is the share of the day that had data; a day below 100% has an explained gap (see *Health & gaps*). "
    "House consumption is derived (import + generation - export)."
)

daily_dash = dashboard(
    "daily-energy",
    "Daily energy",
    [
        panel(1, "Grid import today (kWh)", "stat", 0, 0, 5, 4, [today_so_far("grid_import")], unit="kwatth", options=STAT,
              description="Energy since local midnight, integrated from the live power.", defaults={"noValue": "no data", "decimals": 2}),
        panel(2, "Grid export today (kWh)", "stat", 5, 0, 5, 4, [today_so_far("grid_export")], unit="kwatth", options=STAT,
              description="Energy since local midnight, integrated from the live power.", defaults={"noValue": "no data", "decimals": 2}),
        panel(3, "Solar production today (kWh)", "stat", 10, 0, 5, 4, [today_so_far("generation")], unit="kwatth", options=STAT,
              description="Energy since local midnight, integrated from the live power.", defaults={"noValue": "no data", "decimals": 2}),
        panel(4, "House consumption today (kWh)", "stat", 15, 0, 5, 4, [today_so_far("house_consumption")], unit="kwatth", options=STAT,
              description="Energy since local midnight, integrated from the live power.", defaults={"noValue": "no data", "decimals": 2}),
        panel(5, "EV charging today (kWh)", "stat", 20, 0, 4, 4, [today_so_far("ev_charge")], unit="kwatth", options=STAT,
              description="Energy since local midnight, integrated from the live power.", defaults={"noValue": "no data", "decimals": 2}),
        panel(6, "Production, consumption, import and export per day", "timeseries", 0, 4, 12, 9,
              [daily(["production_wh", "consumption_wh", "import_wh", "export_wh"])], unit="kwatth", options=LEGEND, defaults=BARS),
        panel(7, "EV energy per day: solar and grid", "timeseries", 12, 4, 12, 9,
              [daily(["ev_solar_wh", "ev_grid_wh"])], unit="kwatth", options=LEGEND,
              defaults={**BARS, "custom": {**BARS["custom"], "stacking": {"mode": "normal"}}}),
        panel(8, "Self-consumption rate per day", "timeseries", 0, 13, 8, 8,
              [daily(["self_consumption_ratio"], scale="")], unit="percentunit", options=LEGEND, defaults=BARS),
        panel(9, "Solar-powered EV share per day", "timeseries", 8, 13, 8, 8,
              [daily(["ev_solar_ratio"], scale="")], unit="percentunit", options=LEGEND, defaults=BARS),
        panel(10, "Coverage per day (share of the day with data)", "timeseries", 16, 13, 8, 8,
              [daily(["coverage"], scale="")], unit="percentunit", options=LEGEND,
              description="Below 100% means part of the day has no data.", defaults={**BARS, "min": 0, "max": 1}),
        panel(11, "Daily values (use Inspect > Data > Download CSV)", "table", 0, 21, 24, 10, [daily_table_q],
              description="One row per local day in kWh; a missing value is empty, never zero.", defaults={"decimals": 2}),
        text(12, "Where these figures come from", 0, 31, 24, 5, daily_note),
    ],
    time=("now-30d", "now"),
    tags=["energy", "daily"],
    links=[{"title": "Live & daily", "type": "link", "url": "/d/live-daily", "icon": "dashboard"}],
)
write("daily-energy", daily_dash)

# ---------------------------------------------------------------- Explore & export
export_src = (ROOT / "influxdb/tasks/export-query.flux").read_text()
export_src = re.sub(
    r"// PARAMETERS BEGIN.*?// PARAMETERS END",
    f'option location = timezone.location(name: "{TZ}")\n\n'
    "start = v.timeRangeStart\nstop = v.timeRangeStop\n"
    "quantities = ${quantity:json}\nresolution = \"${resolution}\"",
    export_src,
    flags=re.S,
)
# The plotted series keeps the time column (the table below has the export columns).
export_series_q = export_src[: export_src.index("    |> map(\n        fn: (r) =>\n            ({\n                timestamp_utc")]
templating = [
    {"name": "quantity", "label": "Quantities", "type": "custom", "multi": True, "includeAll": False,
     "query": "grid_import,grid_export,generation,house_consumption,ev_charge",
     "current": {"selected": True, "text": ["grid_import", "generation"], "value": ["grid_import", "generation"]},
     "options": [{"selected": q in ("grid_import", "generation"), "text": q, "value": q}
                 for q in ("grid_import", "grid_export", "generation", "house_consumption", "ev_charge")]},
    {"name": "resolution", "label": "Resolution", "type": "custom", "multi": False, "includeAll": False,
     "query": "minute,hour,day,month", "current": {"selected": True, "text": "day", "value": "day"},
     "options": [{"selected": r == "day", "text": r, "value": r} for r in ("minute", "hour", "day", "month")]},
]  # fmt: skip
explore = dashboard(
    "explore-export",
    "Explore & export",
    [
        panel(1, "Selected quantities", "timeseries", 0, 0, 24, 9, [export_series_q],
              unit="watth",
              description="Pick the quantities and resolution above and the date range at the top right.",
              defaults={"custom": {"spanNulls": False}},
              options=LEGEND),  # fmt: skip
        panel(2, "Export table (use Inspect > Data > Download CSV)", "table", 0, 9, 24, 12, [export_src],
              description="Columns follow contracts/export-format.md. Missing periods have an empty value, never zero. "
              "Download with the panel menu: Inspect > Data > Download CSV."),  # fmt: skip
        text(3, "Custom ranges and what-if analysis", 0, 21, 24, 4,
             "For a range outside this dashboard, or to analyse with other assumptions (for example adding a battery), "
             "see `docs/export-and-analysis.md` and the parameterised query `influxdb/tasks/export-query.flux`."),  # fmt: skip
    ],
    templating=templating,
    time=("now-1y", "now"),
    tags=["energy", "export"],
)
write("explore-export", explore)
print("dashboards written")
