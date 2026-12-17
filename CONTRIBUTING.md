# Contributing

Thanks for helping. This page covers setting up, running the tests, and what a
change should include. Agents: [AGENTS.md](AGENTS.md) has the same rules in short.

## Set up

```bash
git clone https://github.com/lehelkovach/cuttlefish-cloud-phone.git
cd cuttlefish-cloud-phone
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
```

The offline tests need no phone, KVM, Docker, OCI account or OBS.

## Run the tests

```bash
./cloud-phone test --coverage --fail-under 70   # the gate: run it before every merge
./cloud-phone test --list                       # list suites
./cloud-phone test --suite control-api          # one suite (or a comma list)
./cloud-phone test --rung 1                     # one rung of the ladder
./scripts/run-tests.sh --plan --rung 0          # show what a rung would run
```

`./cloud-phone test` runs `scripts/run-tests.sh`. Each suite's output goes to
`.test-reports/<suite>.log`; with `--coverage` you also get `coverage.txt`,
`coverage.xml` and `htmlcov/` there. Coverage is measured over `api/`.

### The test ladder

Put a new test on the lowest rung that would catch the bug. A rung only means
something if the rungs below it are green.

| Rung | Kind | Suites |
|---|---|---|
| 0 | Unit: log labels, script syntax and `--help`/`--dry-run` contracts, UI command translation | `logging`, `scripts-contract`, `ui-control` |
| 1 | Component: the Control API through Flask's test client with ADB faked | `control-api`, `device-input`, `app-install`, `mobile-ready` |
| 2 | Script contracts: the RTMP bridge and its pixel-exact check against fakes | `rtmp-bridge` |
| 4 | Live: a real Control API on a real host | `live`, `agent-api` (with `--live --api-url`) |

Rung 3 (orchestrator, Control API and OSLO together) lives in
[oslo-orchestrator](https://github.com/lehelkovach/oslo-orchestrator), which
tests against this repo's Control API.

### Live tests

```bash
./cloud-phone test --live --suite live --api-url http://<host>:8080
./cloud-phone test --live --suite agent-api --api-url http://<host>:8080
./cloud-phone bridge-test --vm <host>       # synthetic stream, pixel-exact
./cloud-phone obs-check --vm <host>         # while a real OBS session streams
```

### CI

`.github/workflows/ci.yml` runs the same gate on manual dispatch only (the
owner's Actions budget is spent). Run the gate locally before a merge.

## Making a change

- Write the failing test first, then the change, then watch it pass.
- Shell scripts must pass `bash -n`, source `scripts/lib/log.sh`, accept
  `--help`, and offer `--dry-run` when they touch a host or the cloud.
- Every new code path logs through `api/cloudphone_logging.py` (Python) or
  `scripts/lib/log.sh` (shell) with a label from [docs/logging.md](docs/logging.md).
  New labels go in both files; `tests/test_logging.py` fails if they differ.
  Android's own logs stay in logcat; do not re-log them.
- New environment variables go in [docs/configuration.md](docs/configuration.md)
  and, if users need them, `.env.example`.
- New or changed endpoints go in [docs/api/control-api.md](docs/api/control-api.md).
  The Control API is shared with redroid-cloud-phone; keep the two compatible.
- Add a change note in `.AGENT/changes/` (see its README).
- Never commit tokens, keys, IP addresses of your own hosts, or OBS stream keys.

## Reporting bugs

Open a GitHub issue with what you ran, what you expected, and what happened,
including the `/health` output and relevant `GET /logs` lines with tokens
removed. For security problems, see [SECURITY.md](SECURITY.md).
