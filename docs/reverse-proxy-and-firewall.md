# Putting the services behind the DSM reverse proxy and firewall (assessment, not implemented)

Status: **assessment of 2026-12-12; nothing described here is applied yet.** The goal is to reach
Grafana, Home Assistant and (optionally) InfluxDB only through the Synology reverse proxy on HTTPS,
and to restrict access to the HTTPS port with the DSM firewall. This document records what would
and would not break, what has to change, and the open decisions. Items marked *(untested)* are
assumptions about DSM or configuration that were not tried on this NAS or locally.

## Today

All services use host networking and listen on every interface of the NAS: Home Assistant on 8123,
Grafana on 3000, InfluxDB on 8086 (`compose/docker-compose.yml`; see `docs/nas-setup.md`, section 1).
Access control is each service's own login; the network perimeter is the household operator's
responsibility.

## What keeps working (checked in the repository)

| Traffic | How it connects | Effect |
|---|---|---|
| Grafana to InfluxDB | `http://127.0.0.1:8086` (`grafana/provisioning/datasources/influxdb.yaml`) | none |
| Importer to InfluxDB | `INFLUXDB_URL` = `http://127.0.0.1:8086` | none |
| Home Assistant to InfluxDB | UI entry with `http://127.0.0.1:8086` (`docs/nas-setup.md`, section 6) | none |
| Task and token scripts, backup task | run inside the InfluxDB container, `127.0.0.1:8086` | none |
| Health probes, importer requests to the myenergi cloud | outbound `curl` and HTTPS requests | none: the DSM firewall filters inbound traffic by default *(untested)* |

The DSM firewall does not filter loopback traffic *(untested)*. Because the containers use host
networking, DSM firewall rules do apply to their ports (ports published by Docker's bridge
networking would bypass the firewall, which is not the case here).

## What needs a change

1. **Home Assistant** has no `http:` block in `homeassistant/configuration.yaml`. Behind a proxy it
   refuses the forwarded requests. It needs `use_x_forwarded_for: true` and
   `trusted_proxies: [127.0.0.1, ::1]`. The proxy rule must pass **WebSocket** headers (DSM: Control
   Panel → Login Portal → Advanced → Reverse Proxy → the rule → Custom Header → Create → WebSocket),
   or the UI and the setup scripts hang.
2. **Grafana** needs `GF_SERVER_ROOT_URL` set to its public address (currently only the login
   settings are in the compose file), and WebSocket headers on its rule for live panels.
3. **One hostname per service, not subpaths.** For example `grafana.<domain>` and `ha.<domain>`, with
   a certificate covering them (a wildcard, or one entry per name). Subpaths would break the two
   absolute dashboard links (`/d/daily-energy` and `/d/live-daily`), need extra Grafana settings, and
   are not supported by Home Assistant at all.
4. **Workstation scripts.** `homeassistant/setup/setup_myenergi.py` and `verify_entity_policy.py` read
   `HOMEASSISTANT_URL` (default `http://localhost:8123`) and talk REST plus WebSocket
   (`homeassistant/setup/_common.py` turns `https://` into `wss://` itself). Set it to the proxied
   `https://ha.<domain>`. The certificate must be trusted by the workstation: a certificate for the
   domain works, a self-signed one fails. `docs/nas-setup.md` still shows `http://<nas>:8123` in three
   places, to be updated when this is applied.
5. **Checks from outside the NAS** that use `http://<nas>:8086` (for example read-only queries from the
   workstation) need an `https://influx.<domain>` rule or must run over SSH.

## Firewall pitfalls

- **Do not deny everything except 443.** The workflow also needs Synology Drive sync from the
  workstation (its client port, 6690, or the DSM HTTPS port), SSH (22) and the DSM web UI (5001).
  Allow the LAN subnet to those first, keep a second admin session open while applying the rules,
  and apply them with a rollback timer if DSM offers one *(untested)*.
- **Cloudflare tunnel.** A `cloudflare-cloudflared` container runs on the NAS (outside this
  project's Compose file). If its ingress rules target the NAS IP and one of these ports, the
  firewall can block it. Check its targets before applying. If a service is exposed through the
  tunnel instead, the tunnel bypasses both the reverse proxy and the firewall.
- **Hyper Backup, Task Scheduler and the backup task** need nothing from the network: they act on
  the NAS itself.

## Recommended hardening on top *(untested)*

Binding the services to loopback makes the reverse proxy the only path, so a reset or mistaken
firewall cannot expose the plain-HTTP ports:

| Service | Setting |
|---|---|
| Grafana | `GF_SERVER_HTTP_ADDR: 127.0.0.1` |
| InfluxDB | `INFLUXD_HTTP_BIND_ADDRESS: 127.0.0.1:8086` |
| Home Assistant | `http: server_host: 127.0.0.1` in `configuration.yaml` |

After that, direct access by `http://<nas>:<port>` stops working from the network (use the proxied
hostnames or an SSH tunnel). Consider **not exposing InfluxDB** through the proxy at all: only the
stack's own services use it, and the household uses Grafana. Loopback-only access, with an SSH tunnel
when the InfluxDB UI is needed, removes one administration surface.

## Open decisions

- The domain and the hostnames (for example `grafana.famillelebreuil.net`), and where the DNS records
  live (router, NAS, public DNS).
- Which services to expose: Grafana only, Grafana plus Home Assistant, or all three. The Home
  Assistant mobile app, if used, needs its own external URL setting.
- Whether the Cloudflare tunnel stays, and what it points at.

## Plan when it is applied

1. Prepare the repository changes (Home Assistant `http:` block, Grafana root URL, loopback bindings,
   updated URLs and proxy instructions in `docs/nas-setup.md`) and test them locally with
   `check_config` and throwaway containers.
2. Create the reverse proxy rules and the certificate, with WebSocket headers on the Home Assistant
   and Grafana rules.
3. Check access through the proxy: Grafana login and dashboards, Home Assistant UI, the setup scripts
   with the HTTPS URL.
4. Bind the services to loopback and recreate the containers.
5. Add the firewall rules (allow the LAN subnet to 443, 22, 5001 and the Drive port first, then deny
   the service ports 8123, 3000 and 8086), and test from the LAN and from outside.
6. Check the stack after the change: live data still arrives (`ha_native`), the six tasks run, the
   scheduled `repair` and snapshot jobs succeed, and Grafana shows current data.
