# Setting up Home Assistant for myenergi

The stack definition is in `compose/docker-compose.yml`; Home Assistant reads its configuration
from `homeassistant/` in this repository. Only the myenergi credentials and Home Assistant's own
state (`.storage`) live outside git.

## One-time bootstrap

1. Start the stack (see `specs/001-home-energy-data-platform/quickstart.md` step 2). The first
   start needs internet access: Home Assistant installs the integration's dependency
   (`pymyenergi`) from PyPI.
2. Open `http://<nas>:8123` and create the **owner account** (the onboarding screen).
3. Create a **long-lived access token**: profile page (bottom left) → **Security** tab →
   **Long-lived access tokens** → *Create token*. The token is shown once.
4. Put it in `compose/.env` as `HOMEASSISTANT_API_TOKEN` (the file is gitignored). The same file
   already holds `MYENERGI_HUB_SERIAL` and `MYENERGI_API_KEY`.

## Add the integration and apply the entity policy

From the repository root, with the Python setup dependencies installed
(`pip install -e "importer[setup]"`):

```sh
set -a; . compose/.env; set +a
HOMEASSISTANT_URL=http://<nas>:8123 python homeassistant/setup/setup_myenergi.py
HOMEASSISTANT_URL=http://<nas>:8123 python homeassistant/setup/verify_entity_policy.py
```

`setup_myenergi.py`:

- creates the `myenergi` config entry through Home Assistant's config-flow API (hub serial and
  API key from the environment; nothing is printed). An existing entry is kept, so reruns are
  safe;
- sets the polling interval from `homeassistant/setup/entity-policy.yaml` (60 s);
- disables every myenergi entity in the `number`, `select` and `switch` domains in the entity
  registry (these can change device settings: FR-017).

`verify_entity_policy.py` exits non-zero if any such entity is enabled. Run it after every
integration update.

## Limits to know about

- The integration's services (`myenergi_boost`, `myenergi_unlock`, ...) cannot be disabled. They
  are not used by any automation or dashboard here and must not be called.
- The scripts talk to Home Assistant's REST and WebSocket APIs and have been exercised against
  the unit tests only until task T031 runs them on the NAS; record any needed fix there.
- If the cloud refuses the key, the config flow reports `auth`. Regenerating the key in the
  myenergi portal invalidates the old one: update `compose/.env` and rerun the setup script after
  removing the entry in the Home Assistant UI.
