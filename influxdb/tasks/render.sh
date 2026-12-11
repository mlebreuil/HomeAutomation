#!/bin/sh
# Renders a Flux task template (POSIX sh, sourced by init/setup-tasks.sh and scripts/run-flux-tests.sh).
#
# Template directives (one per line):
#   // INCLUDE lib/x.flux     inline another file (imports are hoisted to the top of the result)
#   // ENTITY_MAP_ROWS        rows of entity-map.csv, as Flux records
#   // PROBE_MAP_ROWS         rows of probe-map.csv, as Flux records
#   // PROBE_COLUMN_PAIRS     the same map as {key: entity_id, value: signal column} pairs for dict.fromList
# Placeholders replaced from the environment: __TZ__, __RANGE_START__, __RANGE_STOP__,
# __PROBE_THRESHOLD_MIN__, __DEVICE_THRESHOLD_MIN__, __STORAGE_WARN_PERCENT__, __LOOKBACK__.

TASK_DIR=${TASK_DIR:-/tasks}

# map_rows entity|probe FILE: validate the CSV and print Flux record rows.
map_rows() {
    kind=$1
    file=$2
    [ -r "$file" ] || { echo "missing or unreadable map: $file" >&2; return 1; }
    awk -F, -v kind="$kind" '
        function bad(line) { print "invalid row in " kind "-map.csv at line " line > "/dev/stderr"; failed = 1; exit 1 }
        NR == 1 {
            if (kind == "entity" && ($1 != "entity_id" || $2 != "device" || $3 != "quantity" || $4 != "phase")) {
                print "unexpected entity-map.csv header" > "/dev/stderr"; failed = 1; exit 1
            }
            if (kind == "probe" && ($1 != "entity_id" || $2 != "component" || $3 != "signal")) {
                print "unexpected probe-map.csv header" > "/dev/stderr"; failed = 1; exit 1
            }
            next
        }
        kind == "entity" {
            if (NF != 4 || $1 !~ /^sensor[.]myenergi_helper_[a-z0-9_]+$/ || $2 !~ /^(zappi|harvi)$/ ||
                $3 !~ /^(grid_import|grid_export|generation|house_consumption|ev_charge)$/ ||
                $4 !~ /^(1|2|3|total)$/) bad(NR)
            printf "        {entity_id: \"%s\", device: \"%s\", quantity: \"%s\", phase: \"%s\"},\n", $1, $2, $3, $4
            rows++
        }
        kind == "probe" {
            if (NF != 3 || $1 !~ /^(sensor|binary_sensor)[.][a-z0-9_]+$/ ||
                $2 !~ /^(collector|connection|cloud|access|zappi|harvi|storage)$/ ||
                $3 !~ /^(heartbeat|internet|cloud|access|last_seen|storage_free)$/) bad(NR)
            printf "        {entity_id: \"%s\", component: \"%s\", signal: \"%s\"},\n", $1, $2, $3
            rows++
        }
        END {
            if (!failed && rows == 0) { print kind "-map.csv must contain at least one mapping" > "/dev/stderr"; exit 1 }
        }
    ' "$file"
}

# render_flux FILE: print the rendered task on stdout.
render_flux() {
    entity_rows=$(mktemp)
    probe_rows=$(mktemp)
    pair_rows=$(mktemp)
    if grep -q '^[[:space:]]*// ENTITY_MAP_ROWS' "$1" "$TASK_DIR"/lib/*.flux 2>/dev/null; then
        map_rows entity "$TASK_DIR/entity-map.csv" > "$entity_rows" || { rm -f "$entity_rows" "$probe_rows" "$pair_rows"; return 1; }
    fi
    if grep -qE '^[[:space:]]*// PROBE_(MAP_ROWS|COLUMN_PAIRS)' "$1" "$TASK_DIR"/lib/*.flux 2>/dev/null; then
        map_rows probe "$TASK_DIR/probe-map.csv" > "$probe_rows" || { rm -f "$entity_rows" "$probe_rows" "$pair_rows"; return 1; }
        # {key, value}: the column a probe entity feeds in the per-minute signal table
        awk -F'"' '{ col = $6; if (col == "last_seen") col = $4 "_seen"; printf "        {key: \"%s\", value: \"%s\"},\n", $2, col }' \
            "$probe_rows" > "$pair_rows"
    fi
    awk \
        -v task_dir="$TASK_DIR" \
        -v entity_rows="$entity_rows" \
        -v probe_rows="$probe_rows" \
        -v pair_rows="$pair_rows" \
        -v tz="${TASK_TZ:-UTC}" \
        -v range_start="${RANGE_START:-date.sub(d: 8d, from: now())}" \
        -v range_stop="${RANGE_STOP:-now()}" \
        -v probe_min="${PROBE_THRESHOLD_MIN:-5}" \
        -v device_min="${DEVICE_THRESHOLD_MIN:-15}" \
        -v storage_warn="${STORAGE_WARN_PERCENT:-15}" \
        -v lookback="${GAP_LOOKBACK:-2d}" '
        function emit(line) {
            if (line ~ /^import "/) { if (!(line in seen)) { seen[line] = 1; imports[++ni] = line } return }
            body[++nb] = line
        }
        function process(line,    path, row) {
            if (line ~ /^[[:space:]]*\/\/ INCLUDE /) {
                path = line; sub(/^[[:space:]]*\/\/ INCLUDE /, "", path)
                while ((getline row < (task_dir "/" path)) > 0) process(row)
                close(task_dir "/" path)
                return
            }
            if (line ~ /^[[:space:]]*\/\/ ENTITY_MAP_ROWS[[:space:]]*$/) {
                while ((getline row < entity_rows) > 0) emit(row); close(entity_rows); return
            }
            if (line ~ /^[[:space:]]*\/\/ PROBE_COLUMN_PAIRS[[:space:]]*$/) {
                while ((getline row < pair_rows) > 0) emit(row); close(pair_rows); return
            }
            if (line ~ /^[[:space:]]*\/\/ PROBE_MAP_ROWS[[:space:]]*$/) {
                while ((getline row < probe_rows) > 0) emit(row); close(probe_rows); return
            }
            gsub(/__TZ__/, tz, line)
            gsub(/__RANGE_START__/, range_start, line)
            gsub(/__RANGE_STOP__/, range_stop, line)
            gsub(/__PROBE_THRESHOLD_MIN__/, probe_min, line)
            gsub(/__DEVICE_THRESHOLD_MIN__/, device_min, line)
            gsub(/__STORAGE_WARN_PERCENT__/, storage_warn, line)
            gsub(/__LOOKBACK__/, lookback, line)
            emit(line)
        }
        { process($0) }
        END {
            for (i = 1; i <= ni; i++) print imports[i]
            for (i = 1; i <= nb; i++) print body[i]
        }
    ' "$1"
    status=$?
    rm -f "$entity_rows" "$probe_rows" "$pair_rows"
    return $status
}
