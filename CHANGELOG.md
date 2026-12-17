# Changelog

Release entries are assembled from `.AGENT/changes/` by
`python3 .AGENT/scripts/assemble_changes.py` (see `.AGENT/changes/README.md`).

## Unreleased

### Added
- This repository: the Cuttlefish phone and its OBS → RTMP → nginx-rtmp →
  FFmpeg camera and microphone ingest, split out of redroid-cloud-phone with
  history (2026-12-17). Pools, leases and routing moved to oslo-orchestrator;
  Redroid with Google Play stays in redroid-cloud-phone.
- Clean pixel-copy bridge mode and `./cloud-phone obs-check` (Lehel Kovach).
- `scripts/run-tests.sh --plan`, comma lists for `--suite`, and `--rung 0|1|2|4`
  mapped to this repository's suites.
- `requirements-dev.txt`; agent conventions (`AGENTS.md`, `.AGENT/`).

### Changed
- `./cloud-phone` lists only Cuttlefish commands; `create-golden-image.sh`
  defaults to `cuttlefish` and rejects other platforms.
- The gate is `./cloud-phone test --coverage --fail-under 70`.
