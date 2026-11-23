#!/bin/sh
# Creates the shared read-only Viewer account (FR-021). Run once after Grafana first starts:
#   set -a; . compose/.env; set +a; grafana/init/provision-viewer.sh
# The password comes from compose/.env (GRAFANA_VIEWER_PASSWORD) and is never printed.
set -eu
GRAFANA_URL="${GRAFANA_URL:-http://localhost:3000}"
curl -fsS -u "admin:${GRAFANA_ADMIN_PASSWORD}" -H 'Content-Type: application/json' \
  -X POST "${GRAFANA_URL}/api/admin/users" \
  --data "{\"name\":\"Household\",\"login\":\"household\",\"email\":\"household@localhost\",\"password\":\"${GRAFANA_VIEWER_PASSWORD}\"}" \
  >/dev/null
echo "viewer account 'household' created (role Viewer is the default for new users)"
