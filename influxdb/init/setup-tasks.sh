#!/bin/sh
# Registers the Flux tasks in InfluxDB with the `tasks` token (contracts/influxdb-schema.md).
#
#   setup-tasks.sh                       create or update every task (safe to repeat)
#   setup-tasks.sh register NAME...      create or update only the named tasks
#   setup-tasks.sh list                  show the registered tasks
#   setup-tasks.sh backfill-summaries [YYYY-MM]
#                                        run the hourly, daily and monthly summaries month by month
#                                        from the given month (default 2021-02) up to now, for the
#                                        history written by the importer
#
# Templates live in influxdb/tasks/ (mounted at /tasks) and are rendered by render.sh: the entity
# and probe maps are expanded, shared code from lib/ is inlined, and the time zone (TZ) is set.
# Run inside the influxdb container, for example:
#   docker compose --env-file compose/.env -f compose/docker-compose.yml exec influxdb \
#     sh /docker-entrypoint-initdb.d/setup-tasks.sh
set -eu

TASK_DIR=${TASK_DIR:-/tasks}
export TASK_DIR
# shellcheck source=../tasks/render.sh
. "$TASK_DIR/render.sh"

: "${DOCKER_INFLUXDB_INIT_ORG:?DOCKER_INFLUXDB_INIT_ORG must be set}"
: "${INFLUXDB_TOKEN_TASKS:?INFLUXDB_TOKEN_TASKS must be set}"
TASK_TZ=${TASK_TZ:-${TZ:-UTC}}
export TASK_TZ
export INFLUX_TOKEN="$INFLUXDB_TOKEN_TASKS"
export INFLUX_HOST=http://127.0.0.1:8086

ALL_TASKS="normalise-live gap-detection health-status downsample-hourly downsample-daily downsample-monthly"
RENDERED_FILE="$(mktemp)"
trap 'rm -f "$RENDERED_FILE"' EXIT HUP INT TERM

# The summary tasks recompute a trailing window on every run, so periods filled later by the
# repair command are updated: 8 days (the repair covers 7), and 40 days for the monthly summary.
range_start_for() {
    case "$1" in
        downsample-monthly) echo 'date.sub(d: 40d, from: now())' ;;
        *) echo 'date.sub(d: 8d, from: now())' ;;
    esac
}

render_task() { # name
    [ -r "$TASK_DIR/$1.flux" ] || { echo "unknown task: $1" >&2; return 1; }
    RANGE_START=$(range_start_for "$1") render_flux "$TASK_DIR/$1.flux"
}

task_id() { # name
    influx task list --org "$DOCKER_INFLUXDB_INIT_ORG" --hide-headers | awk -F'\t' -v n="$1" '$2 == n { print $1; exit }'
}

register() { # name
    render_task "$1" > "$RENDERED_FILE"
    id=$(task_id "$1")
    if [ -n "$id" ]; then
        influx task update --id "$id" --file "$RENDERED_FILE" > /dev/null
        echo "task $1 updated ($id)"
    else
        influx task create --org "$DOCKER_INFLUXDB_INIT_ORG" --file "$RENDERED_FILE" > /dev/null
        echo "task $1 created"
        # A token without read:tasks can create tasks but not list them, so every run would add
        # another copy. Stop at once instead.
        [ -n "$(task_id "$1")" ] || {
            echo "task $1 is not visible after creation: the tasks token needs read:tasks" >&2
            exit 1
        }
    fi
}

backfill_summaries() { # YYYY-MM
    year=${1%-*}
    month=${1#*-}
    month=${month#0}
    now_year=$(date -u +%Y)
    now_month=$(date -u +%m)
    now_month=${now_month#0}
    while [ "$year" -lt "$now_year" ] || { [ "$year" -eq "$now_year" ] && [ "$month" -le "$now_month" ]; }; do
        next_year=$year
        next_month=$((month + 1))
        if [ "$next_month" -gt 12 ]; then next_month=1; next_year=$((year + 1)); fi
        mid=$(printf '%04d-%02d-15T12:00:00Z' "$year" "$month")
        next_mid=$(printf '%04d-%02d-15T12:00:00Z' "$next_year" "$next_month")
        for name in downsample-hourly downsample-daily downsample-monthly; do
            # whole local months: from the start of this month to the start of the next one
            RANGE_START="date.truncate(t: $mid, unit: 1mo)" \
            RANGE_STOP="date.truncate(t: $next_mid, unit: 1mo)" \
                render_flux "$TASK_DIR/$name.flux" > "$RENDERED_FILE"
            influx query --org "$DOCKER_INFLUXDB_INIT_ORG" --file "$RENDERED_FILE" > /dev/null
        done
        printf 'summaries %04d-%02d done\n' "$year" "$month"
        year=$next_year
        month=$next_month
    done
}

case "${1:-all}" in
    all)
        for name in $ALL_TASKS; do register "$name"; done
        ;;
    register)
        shift
        [ "$#" -gt 0 ] || { echo "usage: $0 register NAME..." >&2; exit 2; }
        for name in "$@"; do register "$name"; done
        ;;
    list)
        influx task list --org "$DOCKER_INFLUXDB_INIT_ORG"
        ;;
    backfill-summaries)
        backfill_summaries "${2:-2021-02}"
        ;;
    *)
        echo "usage: $0 [register NAME... | list | backfill-summaries [YYYY-MM]]" >&2
        exit 2
        ;;
esac
