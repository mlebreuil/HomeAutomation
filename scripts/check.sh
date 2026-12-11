#!/usr/bin/env bash
# Repository checks: yamllint, ruff, pytest, docker compose config, retention, Flux tests.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== yamllint =="
if command -v yamllint >/dev/null; then yamllint .; else uvx yamllint .; fi

echo "== ruff =="
(cd importer && ruff check . ../homeassistant/setup && ruff format --check . ../homeassistant/setup)

echo "== pytest =="
(cd importer && pytest -m "not integration")

echo "== docker compose config =="
env_file=compose/.env
[ -f "$env_file" ] || env_file=compose/.env.example
docker compose --env-file "$env_file" -f compose/docker-compose.yml config --quiet

echo "== retention (FR-006) =="
buckets=influxdb/init/setup-buckets.sh
expect() { # bucket retention
    grep -Eq "^make_bucket $1 $2\$" "$buckets" || { echo "retention of $1 must be $2 in $buckets" >&2; exit 1; }
}
expect energy_raw 0s       # infinite
expect energy_hourly 0     # infinite
expect energy_daily 0      # infinite
expect energy_monthly 0    # infinite
expect health 365d
if grep -rIl "energy_yearly" influxdb compose grafana homeassistant --include='*' 2>/dev/null | grep -q .; then
    echo "no energy_yearly bucket may be configured (yearly views are query-time)" >&2
    grep -rIn "energy_yearly" influxdb compose grafana homeassistant >&2
    exit 1
fi
grep -q "DOCKER_INFLUXDB_INIT_RETENTION: 0s" compose/docker-compose.yml || { echo "initial bucket retention must be 0s" >&2; exit 1; }

echo "== flux tests =="
if command -v docker >/dev/null && docker info >/dev/null 2>&1; then
    scripts/run-flux-tests.sh
else
    echo "docker not available: Flux tests skipped" >&2
fi

echo "All checks passed."
