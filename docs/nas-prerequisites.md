# NAS prerequisites for deployment and testing

What must exist on the Synology before the stack is deployed and tested over SSH (tasks T031 and
later). The goal is a **dedicated, tightly limited deploy account**. Docker access on a Synology
is effectively root on the NAS, so the controls below limit who can use the account and from
where; they are not a barrier against what a docker user could do.

Menu names and paths are those of DSM 7 and may differ slightly on your version. Check each item
on the NAS and fix this document if it is wrong.

## 1. Software on the NAS

| Item | Notes |
|---|---|
| DSM 7.x | Record the exact version in `docs/inventory.md`. |
| Container Manager | Provides `docker` and `docker compose`. Check with `docker compose version` over SSH. |
| Git | Install the **Git Server** package from Package Center (it provides the `git` command). Check with `git --version`. |
| Internet access from the NAS | Needed for image pulls, for Home Assistant to install `pymyenergi` on first start (`homeassistant/custom_components/myenergi/VERSION.md`), and for the myenergi cloud. |

## 2. Project folder

1. Create a shared folder (for example `docker`) with a subfolder `homeautomation`. This is the
   folder covered by the Synology backup (FR-019).
2. Layout used by the compose file (`NAS_VOLUME_ROOT` points at it):
   - `homeautomation/repo/`: the git clone of this repository;
   - `homeautomation/influxdb/{data,config}`, `homeautomation/grafana/data`,
     `homeautomation/homeassistant`, `homeautomation/importer`: container data (bind mounts).
3. Set `NAS_VOLUME_ROOT=/volume1/docker/homeautomation` (adjust the volume) in `compose/.env`.

## 3. The deploy account

1. **Create a user** (Control Panel → User & Group → Create), for example `deploy`, used by
   nothing else.
2. **Group**: DSM lets only members of the `administrators` group log in over SSH, so the account
   must be in it. There is no supported workaround.
3. **Applications**: Control Panel → User & Group → edit `deploy` → *Permissions / Applications*:
   **deny every DSM application**. The account then cannot use the web UI, File Station or
   other services, only SSH.
4. **Shared folders**: read/write on `docker` only; no access to any other shared folder. Treat
   this as hygiene, not a hard limit (see the note at the top).
5. **Quota and other services**: no SMB/FTP/Drive access for this account.

## 4. SSH access

1. Enable SSH: Control Panel → Terminal & SNMP → *Enable SSH service*. Consider a non-default
   port.
2. **Key only**: create a dedicated key pair on the workstation (`ssh-keygen -t ed25519 -f
   ~/.ssh/nas-deploy`, no passphrase, so a session can run non-interactively) and add the public
   key to `~deploy/.ssh/authorized_keys` on the NAS (mode `600`, `.ssh` mode `700`, home
   directory not group- or world-writable). Disable password login for SSH where DSM allows it,
   or use a very long unique password you never reuse.
3. **Alias** in `~/.ssh/config` on the workstation:

   ```text
   Host nas-deploy
     HostName <nas address>
     User deploy
     IdentityFile ~/.ssh/nas-deploy
     IdentitiesOnly yes
   ```

4. **Firewall**: Control Panel → Security → Firewall: allow SSH only from the workstation's IP
   address; deny it from everywhere else. Keep the NAS off the internet (no port forward to SSH).

## 5. Docker access

Container Manager's socket is normally usable by root only. Pick the least permissive option that
works, and record which one you chose:

- **Preferred**: `sudo` limited to the docker binaries. Create `/etc/sudoers.d/deploy` (mode
  `440`, owner root) with a line such as
  `deploy ALL=(root) NOPASSWD: /usr/local/bin/docker`. Find the real path with `which docker`
  and use the same path (and only that binary). Commands then run as `sudo docker compose ...`.
- **Alternative**: add `deploy` to a docker group and give that group the socket. DSM updates can
  reset this; re-check after each update.

Either way the account can start any container, so it can read any file on the NAS. That is why
sections 3, 4 and 8 matter.

## 6. Git on the NAS

1. As `deploy` on the NAS, create a deploy key: `ssh-keygen -t ed25519 -f ~/.ssh/github-deploy`
   (no passphrase).
2. In the GitHub repository: Settings → Deploy keys → add the public key, **read-only**
   (do not tick "Allow write access"). The NAS can pull but never push.
3. Clone the repository over SSH into `homeautomation/repo/`.
4. Updates flow one way: commit and push from the workstation, then `git pull` on the NAS.

## 7. Secrets on the NAS

- `compose/.env` lives **only on the NAS**: owner `deploy`, mode `600`. It holds the myenergi hub
  serial and API key, the InfluxDB, Grafana and Home Assistant tokens, and the time zone
  (`TZ`) and `NAS_VOLUME_ROOT`.
- `homeassistant/secrets.yaml` likewise (gitignored, mode `600`).
- Commands run with these files but never print them. Nothing from them is copied back into the
  repository (SC-009).

## 8. Limits of the deploy session

- One account, one key, one allowed source IP.
- Time-boxed: disable the account when deployment and tests are finished (section 9).
- Optional, stricter: a forced command in `authorized_keys` (`command="/path/to/deploy-wrapper"`)
  that only allows a fixed set of actions (`pull`, `up`, `down`, `ps`, `logs`, `run-job`,
  `exec`). Much tighter, but less flexible when debugging. Decide before the first session.

## 9. Teardown after the deployment and tests

- Disable or delete the `deploy` account and remove its keys.
- Remove `/etc/sudoers.d/deploy` (or the docker group membership).
- Delete the read-only deploy key from the GitHub repository settings.
- Remove the SSH firewall allow rule, and disable SSH if it was only enabled for this.
- If the account is reused later for updates, keep only the pieces needed.
- Rotate the myenergi API key and the InfluxDB tokens if there is any doubt about exposure
  during the session.

## 10. Tests that need something other than SSH

- **Internet outage (T044, SC-005)**: block the NAS's internet access for about 20 minutes, with
  a DSM firewall or router rule that you apply. As an approximation, the Home Assistant
  container's network can be cut; agree which before the test.
- **Storage warning (SC-011)**: lower the warning threshold temporarily instead of filling the
  volume.
- **Home Assistant owner account and token (T031)**: created in the browser by you
  ([setup-homeassistant.md](setup-homeassistant.md)).

## 11. Checklist

- [ ] DSM 7, Container Manager and Git Server installed; versions recorded
- [ ] Shared folder `docker/homeautomation` created and included in the Synology backup
- [ ] `deploy` user: administrators group, all DSM applications denied, access to `docker` only
- [ ] SSH enabled, key-only, restricted to the workstation IP in the firewall
- [ ] Docker access granted by `sudo` for the docker binary (or the group alternative)
- [ ] Read-only GitHub deploy key added; repository cloned into `repo/`
- [ ] `compose/.env` and `homeassistant/secrets.yaml` created on the NAS, mode `600`
- [ ] Decision on the plain account or the forced-command wrapper
- [ ] Teardown planned (section 9)
