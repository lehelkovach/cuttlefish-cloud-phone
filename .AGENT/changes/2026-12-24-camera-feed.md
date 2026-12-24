# The OBS stream can be the phone's camera

- **Date:** 2026-12-24
- **What changed:** `scripts/cuttlefish-camera-feed.sh` keeps a named pipe full of raw frames from the OBS stream, and `--camera-feed back|front` on the installer launches Cuttlefish with that pipe as the phone's camera (`--media=v4l2_stream_proxy`). `cuttlefish-phase1-setup.sh` gains `--media` and `--print-launch`; x86_64 hosts no longer warn.
- **Why:** the stream stopped one step short of the guest's camera; current Cuttlefish host tools provide that step.
- **Verified by:** `tests/test_camera_feed.py`; a run with real OBS Studio 30.0.2 and nginx-rtmp (report `2026-12-24-obs-as-phone-camera.md`). Not verified: a booted Cuttlefish guest (no KVM host), the systemd units on a host.
- **User or operator action:** none; the bridge stays the default.
- **Visible to users:** yes
- **Later the same day:** `v4l2_stream_proxy` did not work on a real guest; see `2026-12-24-camera-on-a-real-guest.md`.
