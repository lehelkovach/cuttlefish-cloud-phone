# Cuttlefish phone split out of redroid-cloud-phone

- **Date:** 2026-12-17
- **What changed:** The Cuttlefish phone, its OBS → RTMP camera and microphone ingest, the shared Control API and their docs now live in this repository, with their git history. The CLI, test runner and docs name only what is here; pools and routing are in oslo-orchestrator, Google Play phones in redroid-cloud-phone.
- **Why:** The owner asked for one repository per phone image, so OSLO's orchestrator can pick Redroid (Play, no camera) or Cuttlefish (camera, no Play) and outside users can find each.
- **Verified by:** `./cloud-phone test --coverage --fail-under 70` (suites logging, control-api, device-input, app-install, scripts-contract, rtmp-bridge, ui-control, mobile-ready); `tests.test_scripts_contract` checks the CLI lists no Redroid or orchestrator command and every `--rung` names existing suites. Not verified: a live Cuttlefish host (none is running) and a real OBS stream in this repository.
- **User or operator action:** Clone this repository instead of redroid-cloud-phone for a camera phone; unit and script names are unchanged.
- **Visible to users:** yes
