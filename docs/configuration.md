# Configuration

Everything is configured with environment variables. Nothing reads `.env`
automatically; export the variables in your shell, or on a deployed host put
them where systemd reads them (see [Deployed hosts](#deployed-hosts)).

Line references point at the code that reads each variable.

## Control API (`api/server.py`)

| Variable | Default | What it does | Read at |
|---|---|---|---|
| `API_TOKEN` | empty | Bearer token required on every endpoint except `/health`, `/logs`, `/appium/status` and `/vnc/status`. On a deployed host it lives in `/etc/cloud-phone/control-api.env` (0600), generated there by the installers. **Empty means no authentication, and the API then refuses to listen beyond loopback** (see [Control API token](#control-api-token)). | `api/server.py:55` |
| `API_HOST` | `127.0.0.1` | Listen address. The systemd units set `0.0.0.0`; `install-cuttlefish-cloud-phone.sh --api-host ADDR` (e.g. the private IP) writes it to `control-api.env`, which wins. | `api/server.py` `__main__` |
| `API_ALLOW_NO_TOKEN` | unset | `1` lets a Control API without `API_TOKEN` listen beyond loopback (a lab behind its own firewall). Off by default. | `startup_refusal()` |
| `API_PORT` | `8080` | Listen port | `api/server.py:1690` |
| `API_DEBUG` | `false` | `true` runs Flask in debug mode | `api/server.py:1691` |
| `ADB_CONNECT` | `127.0.0.1:5555` | ADB serial of the phone. A request can override it with the `X-Cloud-Phone-Adb` header. | `api/server.py:49` |
| `UI_BACKEND` | `adb` | Default backend for `/ui/*` commands: `adb` or `appium` | `api/server.py:51` |
| `APPIUM_URL` | `http://127.0.0.1:4723` | Appium server URL. Appium support is not wired up; see [api/control-api.md](api/control-api.md#appium). | `api/server.py:52` |
| `CONFIG_FILE` | `/etc/cloud-phone/config.json` | JSON file behind `GET/POST /config`. The older name `CLOUD_PHONE_CONFIG` is read when `CONFIG_FILE` is unset. | `config_file_path()` |
| `JOB_TTL_SECONDS` | `3600` | How long finished jobs are kept | `api/server.py:55` |
| `JOB_MAX` | `500` | Maximum jobs kept in memory | `api/server.py:56` |
| `PROFILES_DIR` | `/opt/cloud-phone/config/device-profiles` | Directory of `.prop` device profiles for `/device/identity` | `api/server.py:1297` |
| `CLOUD_PHONE_RUNTIME` | `unknown` | Label reported as `runtime` in `/health` and `/vnc/status` (the Cuttlefish install sets `cuttlefish`) | `api/server.py:613`, `api/viewport.py:49` |
| `VNC_PORT` | `5900` | Port reported by `/vnc/status`. No VNC server is started. | `api/viewport.py:29` |
| `VNC_WIDTH` | `REDROID_WIDTH` or `1280` (the variable name is shared with the Redroid image) | Screen width used when the real size cannot be read | `api/viewport.py:23` |
| `VNC_HEIGHT` | `REDROID_HEIGHT` or `720` | Screen height, same fallback | `api/viewport.py:24` |
| `VNC_FPS` | `REDROID_FPS` or `30` | Frame rate reported by `/vnc/status` | `api/viewport.py:33` |
| `APP_INSTALL_DIRS` | `/opt/cloud-phone/apks` | Colon-separated directories `POST /apps/install` may install from by `path` | `api/app_install.py` (`install_dirs`) |
| `APP_INSTALL_MAX_BYTES` | `1073741824` (1 GiB) | Largest download `POST /apps/install` accepts per URL | `api/server.py` |
| `APP_INSTALL_MAX_FILES` | `32` | Most files in one install (split set) | `api/app_install.py` |
| `APP_INSTALL_TIMEOUT` | `300` | Seconds `adb install` may take | `api/server.py` |
| `APP_INSTALL_ALLOW_PRIVATE` | unset | `1`/`true`/`yes` lets install URLs resolve to private, loopback or link-local addresses (e.g. an internal mirror) | `api/server.py` |
| `PLAY_INSTALL_TIMEOUT` | `600` | Default seconds `POST /apps/play/install` waits for Play to finish | `api/server.py` |

### Control API token

The installer (`install-cuttlefish-cloud-phone.sh`)
runs `scripts/ensure-api-token.sh --env-file /etc/cloud-phone/control-api.env`:

- no token there: one is generated on the host (32 random bytes, 64 hex characters)
  and written with mode 0600; it is never printed;
- a token already there, or in `/etc/default/cuttlefish-cloud-phone` from an older
  install (`--migrate-from`): it is kept, so a live phone's callers keep working.

Both Control API units read `/etc/cloud-phone/control-api.env` last. Callers
need the same value: OSLO's `CLOUD_PHONE_API_TOKEN`, the orchestrator's
`ORCH_CONTROL_API_TOKEN`. Copy it with `sudo` on the phone host; never paste it
in a chat or a ticket. `verify-cuttlefish-ingest.sh` (with sudo on the host) reads it
from the same file and sends it through a header on stdin.

Without a token, `api/server.py` refuses to listen on anything but loopback
(`startup_refusal`), unless `API_ALLOW_NO_TOKEN=1`.

**Bind and firewall.** With the token the unit's `0.0.0.0` is acceptable, but the
port is still only for the hosts that drive the phone: on OCI, an NSG or security
list rule allowing tcp/8080 from those hosts' private IPs only (OSLO prod; the
orchestrator), never from `0.0.0.0/0`, and no public IP on a phone host. To bind
the private address only, install with `--api-host <private ip>`.

## Logging (Control API, shell scripts)

| Variable | Default | What it does | Read at |
|---|---|---|---|
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`/`WARN`, `ERROR` | `api/cloudphone_logging.py:74`, `scripts/lib/log.sh:12` |
| `CLOUD_PHONE_VERBOSE` | unset | `1`/`true`/`yes`/`on` forces DEBUG and logs every ADB command at INFO | `api/cloudphone_logging.py:63` |
| `LOG_FORMAT` | `text` | `text` or `json` (one object per line) | `api/cloudphone_logging.py:187`, `scripts/lib/log.sh:11` |
| `LOG_FILE` | empty | Also write to this file. An unwritable path logs a warning. | `api/cloudphone_logging.py:214` |
| `LOG_RING_SIZE` | `4000` | Lines kept in memory for `GET /logs` | `api/cloudphone_logging.py:52` |
| `LOG_TYPE` | `SYS` | Label used by shell scripts that source `scripts/lib/log.sh` | `scripts/lib/log.sh:10` |

Details: [logging.md](logging.md).

## OCI deploy scripts

Read by `deploy-cuttlefish-oci.sh` and `create-golden-image.sh`. Fleet
deploys from a golden image are run by
[oslo-orchestrator](https://github.com/lehelkovach/oslo-orchestrator).

| Variable | Default | What it does | Read at |
|---|---|---|---|
| `COMPARTMENT_ID` | none | Compartment OCID (required to create instances or images) | `scripts/deploy-cuttlefish-oci.sh` |
| `SUBNET_ID` | none | Subnet OCID (required to create instances) | `scripts/deploy-cuttlefish-oci.sh` |
| `AVAILABILITY_DOMAIN` | none | Availability domain (required to create instances) | `scripts/deploy-cuttlefish-oci.sh` |
| `SSH_KEY_FILE` | `~/.ssh/android_arm_cloud_phone_oci.pub` | Public key for new instances; the private key is the same path without `.pub`. `create-golden-image.sh` instead treats it as the private key (default `~/.ssh/android_arm_cloud_phone_oci`). | `scripts/deploy-cuttlefish-oci.sh`, `scripts/create-golden-image.sh:10` |
| `SECURITY_TOKEN_FILE` | `~/.oci/sessions/DEFAULT/token` | If this file exists, `oci` calls use `--auth security_token` | `scripts/deploy-cuttlefish-oci.sh` |

The SSH user is `ubuntu` unless you pass `--ssh-user`; the `SSH_USER`
variable in `.env.example` is not read by the deploy scripts.
`OCI_PROFILE` in `.env.example` is not read by any script.

## Verification scripts

| Variable | Default | What it does | Read at |
|---|---|---|---|
| `VM_HOST`, `DEV_INSTANCE` | empty | Default host for the Cuttlefish validate and bridge-test scripts | `scripts/cuttlefish-phase1-validate.sh:32` |
| `SSH_KEY` | `~/.ssh/android_arm_cloud_phone_oci` | Private key for `verify-ingest` | `scripts/verify-cuttlefish-ingest.sh:30` |

## Tests

| Variable | Default | What it does | Read at |
|---|---|---|---|
| `PYTHON` | `python3` | Interpreter used by `run-tests.sh` | `scripts/run-tests.sh:104` |
| `COVERAGE_FAIL_UNDER` | `80` | Coverage floor for `--coverage` (CI passes `--fail-under 60`) | `scripts/run-tests.sh:44` |
| `TEST_REPORT_DIR` | `.test-reports` | Where suite logs and coverage reports go | `scripts/run-tests.sh:49` |
| `CLOUD_PHONE_API_URL` | `http://127.0.0.1:8080` | Control API for live suites | `scripts/run-tests.sh:47`, `tests/test_live.py:10` |
| `CLOUD_PHONE_LIVE` | unset | `1` enables `tests/test_live.py` | `tests/test_live.py:9` |
| `CLOUD_PHONE_REAL_DEVICE` | unset | `1` enables the live class in `tests/test_real_app_smoke.py` (drives three real apps) | `tests/test_real_app_smoke.py` |
| `CLOUD_PHONE_API_TOKEN` | unset | Bearer token for `scripts/real-app-smoke.py` (falls back to `API_TOKEN`; `--token-file` wins) | `scripts/real-app-smoke.py` |
| `PUBLIC_IP`, `SSH_USER`, `SSH_KEY` | empty, `ubuntu`, empty | Target for `tests/test_connectivity.py` | `tests/test_connectivity.py:19-21` |

## Deployed hosts

| Host | File | Read by |
|---|---|---|
| Cuttlefish | `/etc/default/cuttlefish-cloud-phone` (`CF_USER`, `CF_DIR`, `CF_CPUS`, `CF_MEMORY_MB`, `CF_MEDIA`, `ADB_CONNECT`, `CF_API_FROM`, `RTMP_URL`, `FRONT_SINK_URI`, `BACK_SINK_URI`, `MIC_SINK_URI`) | `cuttlefish-launch.service`, `cuttlefish-rtmp-bridge.service` |
| Cuttlefish | none; use `systemctl edit control-api.service` | `control-api.service` |

