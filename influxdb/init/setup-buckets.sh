#!/bin/sh
# Runs once on the first start of the InfluxDB container (docker-entrypoint-initdb.d).
# Creates the buckets and per-consumer scoped tokens from contracts/influxdb-schema.md.
# InfluxDB generates token values itself, so they are written to a file on the data volume
# (mode 600) to be copied into compose/.env; they are never printed to the log.
set -eu

ORG="${DOCKER_INFLUXDB_INIT_ORG}"
export INFLUX_TOKEN="${DOCKER_INFLUXDB_INIT_ADMIN_TOKEN}"
TOKENS_FILE=/var/lib/influxdb2/consumer-tokens.env

make_bucket() { # name retention
  existing_id=$(influx bucket list --org "$ORG" --name "$1" --hide-headers 2>/dev/null | cut -f1)
  if [ -n "$existing_id" ]; then
    INFLUX_ORG="$ORG" influx bucket update --id "$existing_id" --retention "$2" >/dev/null
    echo "bucket $1 retention set to $2"
  else
    influx bucket create --org "$ORG" --name "$1" --retention "$2" >/dev/null
    echo "bucket $1 created"
  fi
}

bucket_id() {
  influx bucket list --org "$ORG" --name "$1" --hide-headers | cut -f1
}

# energy_raw keeps full history indefinitely; summaries are also retained indefinitely.
make_bucket energy_raw 0s
make_bucket energy_hourly 0
make_bucket energy_daily 0
make_bucket energy_monthly 0
make_bucket health 365d

RAW=$(bucket_id energy_raw)
HOURLY=$(bucket_id energy_hourly)
DAILY=$(bucket_id energy_daily)
MONTHLY=$(bucket_id energy_monthly)
HEALTH=$(bucket_id health)

make_token() { # description, then influx auth create permission flags
  desc="$1"; shift
  influx auth create --org "$ORG" --description "$desc" "$@" --json |
    sed -n 's/.*"token": *"\([^"]*\)".*/\1/p'
}

umask 077
{
  echo "INFLUXDB_TOKEN_HOMEASSISTANT=$(make_token homeassistant --write-bucket "$RAW" --write-bucket "$HEALTH")"
  echo "INFLUXDB_TOKEN_IMPORTER=$(make_token importer --write-bucket "$RAW" --write-bucket "$HEALTH" --read-bucket "$RAW" --read-bucket "$HEALTH")"
  echo "INFLUXDB_TOKEN_GRAFANA=$(make_token grafana --read-bucket "$RAW" --read-bucket "$HOURLY" --read-bucket "$DAILY" --read-bucket "$MONTHLY" --read-bucket "$HEALTH")"
  echo "INFLUXDB_TOKEN_TASKS=$(make_token tasks --read-bucket "$RAW" --read-bucket "$HEALTH" --read-bucket "$HOURLY" --read-bucket "$DAILY" --read-bucket "$MONTHLY" --write-bucket "$HOURLY" --write-bucket "$DAILY" --write-bucket "$MONTHLY" --write-bucket "$RAW" --write-bucket "$HEALTH" --read-tasks --write-tasks)"
} > "$TOKENS_FILE"
echo "consumer tokens written to $TOKENS_FILE (copy them into compose/.env, then delete the file)"
