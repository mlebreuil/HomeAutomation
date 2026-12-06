#!/bin/sh
set -eu

TASK_DIR=${TASK_DIR:-/tasks}
MAP_FILE="$TASK_DIR/entity-map.csv"
TASK_FILE="$TASK_DIR/normalise-live.flux"
MAP_ROWS_FILE="$(mktemp)"
RENDERED_FILE="$(mktemp)"
trap 'rm -f "$MAP_ROWS_FILE" "$RENDERED_FILE"' EXIT HUP INT TERM

: "${DOCKER_INFLUXDB_INIT_ORG:?DOCKER_INFLUXDB_INIT_ORG must be set}"
: "${INFLUXDB_TOKEN_TASKS:?INFLUXDB_TOKEN_TASKS must be set}"
[ -r "$MAP_FILE" ] || { echo "missing or unreadable entity map: $MAP_FILE" >&2; exit 1; }
[ -r "$TASK_FILE" ] || { echo "missing or unreadable task template: $TASK_FILE" >&2; exit 1; }

awk -F, '
    NR == 1 {
        if ($1 != "entity_id" || $2 != "device" || $3 != "quantity" || $4 != "phase") {
            print "unexpected entity-map.csv header" > "/dev/stderr"
            exit 1
        }
        next
    }
    NF != 4 ||
    $1 !~ /^sensor[.]myenergi_helper_[a-z0-9_]+$/ ||
    $2 !~ /^(zappi|harvi)$/ ||
    $3 !~ /^(grid_import|grid_export|generation|house_consumption|ev_charge)$/ ||
    $4 !~ /^(1|2|3|total)$/ {
        print "invalid row in entity-map.csv at line " NR > "/dev/stderr"
        exit 1
    }
    {
        printf "        {entity_id: \"%s\", device: \"%s\", quantity: \"%s\", phase: \"%s\"},\n", $1, $2, $3, $4
        rows++
    }
    END {
        if (NR < 2 || rows == 0) {
            print "entity-map.csv must contain at least one mapping" > "/dev/stderr"
            exit 1
        }
    }
' "$MAP_FILE" > "$MAP_ROWS_FILE"

awk -v map_file="$MAP_ROWS_FILE" '
    $0 ~ /^[[:space:]]*\/\/ ENTITY_MAP_ROWS$/ {
        while ((getline row < map_file) > 0) print row
        next
    }
    { print }
' "$TASK_FILE" > "$RENDERED_FILE"

if cmp -s "$TASK_FILE" "$RENDERED_FILE"; then
    echo "task template is missing the entity-map insertion point" >&2
    exit 1
fi

export INFLUX_TOKEN="$INFLUXDB_TOKEN_TASKS"
export INFLUX_HOST=http://127.0.0.1:8086

case "${1:-create}" in
    create)
        [ "$#" -le 1 ] || { echo "usage: $0 [create | update TASK_ID]" >&2; exit 2; }
        influx task create --org "$DOCKER_INFLUXDB_INIT_ORG" --file "$RENDERED_FILE"
        ;;
    update)
        [ "$#" -eq 2 ] || { echo "usage: $0 update TASK_ID" >&2; exit 2; }
        influx task update --id "$2" --file "$RENDERED_FILE"
        ;;
    *)
        echo "usage: $0 [create | update TASK_ID]" >&2
        exit 2
        ;;
esac
