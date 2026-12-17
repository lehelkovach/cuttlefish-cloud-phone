# Agent Runbook

Short, stable operational notes that do not belong in `AGENTS.md`. Policy and the steps of
a job are in `AGENTS.md`; release commands are in `.AGENT/changes/README.md`; active work
belongs in an issue or pull request. Never write a secret's value here, only its name.

## Project notes

- How to run the project: `./cloud-phone api-run` (local Control API); on a host, `sudo ./scripts/install-cuttlefish-cloud-phone.sh`
- How to run its tests: `./cloud-phone test --coverage --fail-under 70` (the gate); one suite with `--suite NAME`;
  `--list` names them.
- Where the running product's logs or records are: not deployed yet (no KVM host is running; the 2026 hosts were stopped). Read
  `GET /health` and `GET /logs?type=API,ADB,CVD,NGX,FFM` on the host's Control API; `journalctl -u cuttlefish-rtmp-bridge`; Android's own log with `adb logcat`.
- Accounts and secrets it needs, by name: `API_TOKEN` (in `/etc/cloud-phone/control-api.env` on a host), the OBS stream key, OCI credentials for `deploy`

## Reading logs

```bash
curl -s "http://<host>:<port>/logs?type=API,ADB&n=200" -H "Authorization: Bearer $TOKEN"
sudo journalctl -u <unit> --since "15 min ago" --no-pager
LOG_LEVEL=DEBUG ...   # or CLOUD_PHONE_VERBOSE=1 for every ADB command at INFO
```

Levels and labels: `docs/logging.md`.
