#!/bin/sh
# Creates a new `tasks` token with read and write access to every bucket and prints it as an
# INFLUXDB_TOKEN_TASKS=... line to copy into compose/.env. The token goes to the terminal only.
# Use it to replace a tasks token that lacks read access to the summary buckets. Run once:
#   docker compose --env-file compose/.env -f compose/docker-compose.yml exec influxdb \
#     sh /docker-entrypoint-initdb.d/create-tasks-token.sh
set -eu

: "${DOCKER_INFLUXDB_INIT_ORG:?}"
: "${DOCKER_INFLUXDB_INIT_ADMIN_TOKEN:?}"
export INFLUX_TOKEN="$DOCKER_INFLUXDB_INIT_ADMIN_TOKEN"
export INFLUX_HOST=http://127.0.0.1:8086

bucket_id() {
  id=$(influx bucket list --org "$DOCKER_INFLUXDB_INIT_ORG" --name "$1" --hide-headers | cut -f1)
  [ -n "$id" ] || { echo "bucket $1 not found" >&2; exit 1; }
  echo "$id"
}

RAW=$(bucket_id energy_raw)
HOURLY=$(bucket_id energy_hourly)
DAILY=$(bucket_id energy_daily)
MONTHLY=$(bucket_id energy_monthly)
HEALTH=$(bucket_id health)

json=$(influx auth create --org "$DOCKER_INFLUXDB_INIT_ORG" --description "tasks-$(date +%Y%m%d%H%M)" \
  --read-bucket "$RAW" --read-bucket "$HEALTH" --read-bucket "$HOURLY" --read-bucket "$DAILY" --read-bucket "$MONTHLY" \
  --write-bucket "$RAW" --write-bucket "$HEALTH" --write-bucket "$HOURLY" --write-bucket "$DAILY" --write-bucket "$MONTHLY" \
  --read-tasks --write-tasks --json)
token=$(printf '%s\n' "$json" | sed -n 's/.*"token": *"\([^"]*\)".*/\1/p')
[ -n "$token" ] || { echo "token created but not found in the output" >&2; exit 1; }
echo "INFLUXDB_TOKEN_TASKS=$token"
