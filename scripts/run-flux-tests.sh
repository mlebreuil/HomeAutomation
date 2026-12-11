#!/usr/bin/env bash
# Runs the Flux tests in influxdb/tasks/tests/*_test.flux against a throwaway InfluxDB container.
#
# Each test is a plain Flux script: `// INCLUDE lib/...` lines inline the code under test (the same
# files the tasks are rendered from), and the script yields its differences (testing.diff) or
# unexpected rows, and the test passes only when the query output is empty. Usage: scripts/run-flux-tests.sh [test-name ...]
set -euo pipefail
cd "$(dirname "$0")/.."

image=$(sed -n 's/^ *image: *\(influxdb:[^ ]*\).*/\1/p' compose/docker-compose.yml | head -1)
name="flux-tests-$$"
tmp=$(mktemp -d)
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT

# shellcheck source=../influxdb/tasks/render.sh
TASK_DIR="$PWD/influxdb/tasks"
export TASK_DIR TASK_TZ="${TASK_TZ:-Europe/Paris}"
. "$TASK_DIR/render.sh"

docker run -d --name "$name" --entrypoint sh "$image" -c \
    'influxd --bolt-path /tmp/bolt --engine-path /tmp/engine --http-bind-address 127.0.0.1:8086' >/dev/null
for _ in $(seq 1 30); do
    docker exec "$name" influx setup -f -u tester -p password-for-tests -o test -b test -t token >/dev/null 2>&1 && break
    sleep 1
done

if [ "$#" -gt 0 ]; then
    tests=()
    for t in "$@"; do tests+=("influxdb/tasks/tests/${t%_test.flux}_test.flux"); done
else
    tests=(influxdb/tasks/tests/*_test.flux)
fi

failed=0
for test in "${tests[@]}"; do
    render_flux "$test" > "$tmp/test.flux"
    docker cp "$tmp/test.flux" "$name:/tmp/test.flux"
    if out=$(docker exec -e INFLUX_TOKEN=token "$name" influx query --org test --file /tmp/test.flux 2>&1) && [ -z "$out" ]; then
        echo "PASS $(basename "$test")"
    else
        echo "FAIL $(basename "$test")"
        echo "$out" | sed 's/^/    /'
        failed=1
    fi
done
exit "$failed"
