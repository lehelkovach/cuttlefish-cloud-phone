# Agent Instructions for cuttlefish-cloud-phone

<!-- Length budget: 1000 words, enforced by .AGENT/scripts/check.py. Keep this line. -->

A Cuttlefish Android VM whose camera and microphone are fed from OBS over RTMP, driven by the Control API (`api/`). Google Play lives in redroid-cloud-phone; pools, leases and routing live in oslo-orchestrator. People: [README.md](README.md). Commands and logs:
[.AGENT/RUNBOOK.md](.AGENT/RUNBOOK.md). Contributing and the test ladder:
[CONTRIBUTING.md](CONTRIBUTING.md). Product direction for the whole family:
OSLO's `CLAUDE.md` (osl-oc-agent).

## Start of every job

- Read this file, any more specific `AGENTS.md` below it, the task, and any handoff or
  report that concerns it. Resume from these files, not from memory.
- Check the branch and working tree. Preserve work that is not yours.
- Branches: work on a task branch, merge into `dev`, release `dev` into `main`.

## Authority

May do without asking:

- create branches, commit, push task branches, and open pull requests into `dev`;
- merge into `dev`, and from `dev` into `main`, when the gate below is green on the
  exact commit (the owner's standing order, 2026-12-02);
- run the offline suites and the live read-only checks (`/health`, `/logs`) as often
  as needed.

Always needs the owner's own words (quoted, never inferred from an ambiguous reply):

- sending, posting or publishing anything in the owner's or the organization's name;
- spending money: purchases, paid services, new cloud resources;
- deleting data or rewriting shared history (removing your own finished handoff is not
  deleting data; see Handoff); deleting branches;
- changing production, its configuration, secrets or access;
- creating or resizing OCI instances (a Cuttlefish host needs KVM, which is a paid x86 shape);
- OBS stream keys or RTMP endpoints in anyone's name.

If unsure, treat an action as the second kind. Record a standing permission here with
its date.

- 2026-12-24: "Oslo can requisition a container in a OCI to host, through the
  orchestrator, a cuttlefish cloud phone, and ... the orchestrator will manage, what's
  idle, being used". Only this: the orchestrator creates, starts and stops its own camera
  hosts, within its caps.
- 2026-12-24, "Yes to all" to: rent an Oracle machine for a few hours (about $1) to start
  a real phone and test the OBS camera. One time, not standing.

## Definition of done

1. A failing test first, then the change, then that test passing.
2. The full test run (`./cloud-phone test --coverage --fail-under 70`) is green on the exact commit being
   merged. When other branches are open, combine them first on an integration branch
   (not the main branch) and run it there too.
3. The claim in the pull request is what the tests show and nothing more. Say what was
   not verified (live rungs need a host).
4. A measurement is reported with its size and method, never rounded up.

## Logs

- Every new code path logs: Python through `cloudphone_logging` (`configure(name, log_type=LABEL)`),
  shell through `scripts/lib/log.sh` (`log_info`, `log_error`, ...), with a label from
  `docs/logging.md`. Errors log at ERROR with what failed and the next step; routine
  steps at INFO; per-call detail at DEBUG.
- Read logs at runtime, not only in tests: `GET /logs?type=LABEL,LABEL&n=200` on the
  running service, then the systemd journal. Android's own logs stay in `adb logcat`;
  do not re-log them.
- Never log a token, key, stream key or personal data; name a secret only by its
  variable.

## Rules for this repository

- The Control API (`api/`) is shared with redroid-cloud-phone. A change to a
  route's shape goes to both repositories in the same release train.
- Shell scripts source `scripts/lib/log.sh`, take `--help`, and take `--dry-run`
  when they touch a host or the cloud.

## Evidence and honesty

- Write each audit, diagnosis, measurement or review to
  `.AGENT/reports/YYYY-MM-DD-<slug>.md` and add it to the index in
  `.AGENT/reports/README.md` in the same change.
- Label illustrative numbers as illustrative. A target is not a result.
- Keep observed facts, inferences and what someone said apart; say which one a
  conclusion rests on.

## Outcome check

Tests guard the code, not the outcome.

- Where it runs: not deployed yet (no KVM host is running; the 2026 hosts were stopped)
- What to read there: `GET /health` and `GET /logs?type=API,ADB,CVD,NGX,FFM` on the host's Control API; `journalctl -u cuttlefish-rtmp-bridge`; Android's own log with `adb logcat`
- How often: after every deploy, and before a lease is handed to OSLO

A user-facing change is done when its effect is seen there, or its note says it was not
checked.

## Handoff

- Add one change note when the change works: copy `.AGENT/changes/CHANGE-TEMPLATE.md` to
  `.AGENT/changes/YYYY-MM-DD-<slug>.md`. Release steps are in `.AGENT/changes/README.md`.
- The task record is the issue or pull request; without a tracker, it is the branch and
  its change note.
- Unfinished work goes in a handoff: copy `.AGENT/handoffs/HANDOFF-TEMPLATE.md` to
  `.AGENT/handoffs/<task>.md`, commit it on the task's branch, and name that branch
  in the issue or your message to the next person. Find open work with
  `python3 .AGENT/scripts/check.py --handoffs`.
- Once the change note records the result, remove the handoff in a commit on its branch.
- A session ends with its work committed and pushed. A branch may end with failing tests
  only if a handoff names the failing test.
- Before finishing, run `python3 .AGENT/scripts/check.py`.

## Safety

Never print or commit secrets or personal data; name a secret only by its variable.
