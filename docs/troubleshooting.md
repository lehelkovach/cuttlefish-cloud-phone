# Troubleshooting

Start with the phone's own report:

```bash
curl -s http://<host>:8080/health -H "Authorization: Bearer $API_TOKEN"
```

Look at `status`, `adb_connected`, `auth` and `state.last_adb_error`. For more
detail, run the service with `CLOUD_PHONE_VERBOSE=1` and read
`GET /logs?type=ADB` (see [logging.md](logging.md)). On a deployed host:

```bash
sudo systemctl status cuttlefish-cloud-phone.target
sudo journalctl -u control-api.service -n 100 --no-pager
```

Orchestrator errors (`409 phone not clean`, `pool full`, token mismatch) are in
[oslo-orchestrator](https://github.com/lehelkovach/oslo-orchestrator).

## Authentication and requests

### `/health` says `unauthorized`

The phone may be fine; your token is wrong or missing. Compare the token you
send with `API_TOKEN` on that host.

### `401` with `code: auth_required` or `auth_invalid`

`auth_required`: you sent no token. `auth_invalid`: you sent the wrong one.
Send `Authorization: Bearer <token>`.

### `415 Unsupported Media Type`

The endpoint reads JSON and the request has no `Content-Type:
application/json` header. Add `-H 'Content-Type: application/json'`. For
`DELETE /proxy` and `DELETE /location`, also send `-d '{}'`.

### `verify-phone` fails with `unexpected health status: unauthorized`

`verify-cuttlefish-ingest.sh` does not send a token, so it fails once `API_TOKEN`
is set. Check the phone with `curl` and your token instead.

## OCI deploys

### `COMPARTMENT_ID, SUBNET_ID, and AVAILABILITY_DOMAIN are required`

Export them (see [deploy-oci.md](cuttlefish-ingest.md#deploy)), or pass `--to-instance <IP>`
to reuse an existing instance.

### `SSH private key not found`

The deploy scripts use `SSH_KEY_FILE` (the `.pub` file) and expect the
private key at the same path without `.pub`.

### `create-golden` cannot SSH to the host

`create-golden-image.sh` uses `SSH_KEY_FILE` as the private key. Run it with
`SSH_KEY_FILE=~/.ssh/android_arm_cloud_phone_oci` (no `.pub`).

### `Instance with IP ... not found`

`create-golden-image.sh` looks the instance up by public IP in
`COMPARTMENT_ID`. Check both.

## Cuttlefish

### `/dev/kvm is missing`

The instance does not expose hardware virtualisation, and Cuttlefish cannot
run on it. Check with `test -e /dev/kvm`. Use a shape or host that provides
KVM.

### `launch_cvd/cvd not found`

This repo does not install the Cuttlefish host tools. Install them, then rerun
the installer, or pass `--skip-tools-check` to install the rest first. See
[cuttlefish-ingest.md](cuttlefish-ingest.md#what-you-must-supply).

### ADB to the Cuttlefish guest does not connect

- `cvd fleet` should list your instance (default `cvd-arm64-1`).
- Connect to the serial it reports: `adb connect <serial>`.
- Read the launch log: `/tmp/<instance-name>-launch.log`.
- `control-api.service` uses `ADB_CONNECT=127.0.0.1:5555`. If the guest's
  serial differs, override it with `sudo systemctl edit control-api.service`.

### `dumpsys media.camera` reports no cameras

The runtime check only looks for camera devices. Feeding the bridge output
into the guest's cameras needs injector commands you provide
([cuttlefish-ingest.md](cuttlefish-ingest.md#the-bridge)).

### OBS cannot connect

- TCP 1935 must be open in the security list for OBS's address.
- On the host: `systemctl status nginx-rtmp.service` and
  `curl -s http://127.0.0.1:8081/health` (expects `OK`).
- Bridge logs: `sudo journalctl -u cuttlefish-rtmp-bridge.service -n 100 --no-pager`.

## Tests and CI

### `coverage below 80%`

`./cloud-phone test --coverage` uses a floor of 80% by default; CI uses 60%.
Run `./cloud-phone test --coverage --fail-under 60` to match CI.

### A CI run fails in a few seconds with no steps

The comment at the top of `.github/workflows/ci.yml` notes that a run failing
in 2-3 seconds with `steps=0` and `BlobNotFound` logs is a GitHub Actions
budget block, not a test failure. Check Settings > Billing > Budgets.
