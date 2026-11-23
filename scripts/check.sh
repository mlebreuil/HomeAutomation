#!/usr/bin/env bash
# Repository checks: yamllint, ruff, pytest, docker compose config.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== yamllint =="
yamllint .

echo "== ruff =="
(cd importer && ruff check . ../homeassistant/setup && ruff format --check . ../homeassistant/setup)

echo "== pytest =="
(cd importer && pytest -m "not integration")

echo "== docker compose config =="
env_file=compose/.env
[ -f "$env_file" ] || env_file=compose/.env.example
docker compose --env-file "$env_file" -f compose/docker-compose.yml config --quiet

echo "All checks passed."
