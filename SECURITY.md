# Security

This project gives remote, scriptable control of Android devices, including
an ADB shell in the guest. Treat every exposed port as a way into the phone
and, in some cases, into the host.

## What is exposed by default

| Port | Service | Default exposure | Authentication |
|---|---|---|---|
| 8080 | Control API | `127.0.0.1` when run with `api-run`; **`0.0.0.0` under the systemd units** | None unless `API_TOKEN` is set. The installers do not set it. |
| 5555 | Cuttlefish ADB (`adb connect` target of the Control API) | Host only unless you forward it | None. ADB has no authentication. |
| 1935 | RTMP ingest (Cuttlefish) | All interfaces | None. `allow publish all` in `config/nginx-rtmp.conf`. |
| 8443, 15550-15599 | Cuttlefish WebRTC and control | As configured by `launch_cvd` | See Cuttlefish documentation |
| 127.0.0.1:8081 | nginx status and health | Loopback only | None |

### What an unauthenticated Control API allows

With `API_TOKEN` empty, anyone who can reach port 8080 can:

- run any shell command in the guest (`POST /adb/shell`, `POST /jobs`),
- install APKs (`POST /adb/install`) and push or pull files (`/adb/push`,
  `/adb/pull`),
- change Android settings, the proxy, the location and device identifiers,
- read screenshots and the on-screen UI tree,
- point the API at any other ADB serial it can reach, using the
  `X-Cloud-Phone-Adb` header.

The deployed Control API runs as `root` on the host (`User=root` in the
systemd units). `POST /config` writes a JSON file at `CONFIG_FILE`.

Even with a token set, `GET /health`, `GET /logs`, `GET /appium/status` and
`GET /vnc/status` stay open. `/logs` returns recent log lines, which include
request paths and ADB commands.

### Orchestrator

The orchestrator and its relay are in [oslo-orchestrator](https://github.com/lehelkovach/oslo-orchestrator); its own
security notes are there.

### Golden images

`prepare-golden-image.sh` stops services and clears logs, caches, cloud-init
state and shell history. It does **not** wipe the guest's `/data`. A
Google account signed in on the source phone, app data and cookies are copied
into every instance launched from the image. So is
`/etc/cloud-phone/control-api.env`, including `API_TOKEN`.

## Recommended setup

1. Set `API_TOKEN` on every phone host. Use long random values, e.g.
   `python3 -c 'import secrets; print(secrets.token_hex(32))'`.
2. If an orchestrator drives the phone, give it the phone's `API_TOKEN`
   (oslo-orchestrator calls it `ORCH_CONTROL_API_TOKEN`).
3. In the OCI security list (or NSG) and any host firewall, allow 22, 8080,
   8080, 1935 and 8443 only from addresses you trust. Keep ADB off the
   public interface and use `adb` over an SSH tunnel.
5. Sign out of accounts and clear app data on a source phone before capturing
   a golden image, unless every instance is meant to share that account.
6. Never commit tokens, `.env`, SSH keys, OCI credentials or OBS stream keys.
   `.gitignore` covers the common file names.

## Reporting a vulnerability

Report a vulnerability privately through GitHub: open the **Security** tab of
this repository and use **Report a vulnerability** (GitHub private
vulnerability reporting). Do not open a public issue for it. You should hear
back within seven days; fixes for anything that exposes a phone or a token to
the internet by default are released as soon as they are tested.

