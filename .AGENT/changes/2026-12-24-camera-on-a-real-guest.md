# The phone's camera is the stream on a real Cuttlefish guest

- **Date:** 2026-12-24
- **What changed:** `camera/` holds a patch for Google's emulated Cuttlefish camera, at a pinned commit, that shows the pipe written by `cuttlefish-camera-feed.sh`; it replaces `v4l2_stream_proxy`, for which Android listed no camera. `setup-cuttlefish-host.sh` prepares a clean Ubuntu 24.04 host (installer flag `--setup-host`), `cuttlefish-phone.sh` starts and stops the phone and keeps its data, and `cuttlefish-firewall.sh` opens the stream port and keeps the phone off private networks. `cuttlefish-phase1-setup.sh` and `launch_cvd` are gone, and the Control API's default adb address is `127.0.0.1:6520`.
- **Why:** the first boot on real hardware showed that the previous path did not work.
- **Verified by:** `tests/test_camera_feed.py`, `tests/test_cuttlefish_phone.py`, the patch's own tests, and the runs in report `2026-12-24-obs-as-phone-camera.md`.
- **User or operator action:** a host needs KVM: on OCI `VM.Standard.E5.Flex`, not A1.
- **Visible to users:** yes
