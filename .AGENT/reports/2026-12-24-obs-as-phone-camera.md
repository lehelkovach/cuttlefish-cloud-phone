# OBS as the phone's camera: what was shown and what was not

- **Date:** 2026-12-24
- **Asked by:** the owner
- **Question:** can a live OBS stream be what an Android phone's camera app shows?
- **Verdict:** yes, on a real Cuttlefish guest and on the Android emulator. Open: the stock camera app shows the picture stretched tall.

## Shown on the Android emulator (Android 9, no KVM, one container)

- Path: OBS Studio 30.0.2 (real, on a virtual display) → RTMP → nginx-rtmp with this repository's config → ffmpeg → a stand-in `/dev/video0` → the emulator's `webcam0` → the stock Camera2 app.
- The container's kernel has no V4L2, so `/dev/video0` was a small preloaded library that serves frames from a pipe. On a normal Linux host v4l2loopback does that job.
- A clock drawn in OBS read the same or one second earlier on the phone in the three frames compared by eye (n=3; the clock has 1 s steps).
- Restarting OBS: the picture came back with no action on the phone (n=1).
- A test script photographed the phone's screen and asked a vision model whether someone was waving: "not yet" on an empty scene, "waving" 9.6 s after a cartoon person was switched on in OBS (n=1). This was the script, not OSLO.

## Shown on a real Cuttlefish guest (Android 17, OCI VM.Standard.E5.Flex, 4 OCPU / 32 GB, Ubuntu 24.04)

From a clean Ubuntu image, installed only by `install-cuttlefish-cloud-phone.sh --setup-host --camera-feed back` (commit eab7bf0), driven through the Control API. The stream was a drawn, waving figure with a clock.

| Check | Result |
|---|---|
| Install, to a healthy phone | 376 s (another run: 368 s) |
| Wrong stream key | refused |
| Right key, camera app opened | the stream is the preview; clock 22:50:55 in a picture taken at 22:50:56 (n=1; an earlier run 1 s, n=1) |
| `GET /ingest` asked 20 times while streaming | 20 of 20 "publishing" |
| Stream stopped | waiting card in the picture 14 s later |
| Stream started again, twice | picture back both times (looked 14 s and 8 s later) |
| Reboot | healthy 58 s after boot, a setting saved before it was kept (n=1, run before) |
| Phone service stopped and started while streaming (commit 85c6236) | up in 41 s including the stop, past the lock screen, live picture back, a setting changed about 10 s before the stop kept (n=1) |
| Started from a custom image made by `prepare-golden-image.sh --platform cuttlefish` (same commit) | healthy when first looked at, 89 s after boot; the API token was the one given to that machine at launch; a call without a token got 401; live picture 1 s behind; stream key removed: waiting card 14 s later (n=1) |
| From the phone | the web is reachable; the cloud's metadata address is refused |

What did not work, and why:

- `v4l2_stream_proxy`: Android listed 0 cameras (back 1280x720, external 1280x720, back 640x480). The patched emulated camera replaced it.
- USERPTR buffers: the phone's camera service failed with `VIDIOC_REQBUFS failed: Invalid argument` and the app said "Can't connect to the camera". MMAP works.
- One nginx worker per CPU: the Control API said "publishing" while the camera showed the waiting card, because nginx-rtmp keeps a stream inside the worker it arrived at. The test had replaced that line of the config, so it did not see it. Now one worker, and the test uses the config as it is.
- After a stop and a start the phone sat on its lock screen with the camera app behind it. Every start now ends past it.
- After a stop and a start the camera showed Google's built-in scene: a bare `cvd start` does not remember the flags the phone was made with. They are now passed at every start.
- A setting changed in the second before a stop was gone after the next start; app data from 20 s before was kept. A stop now waits 10 s before it writes to disk.
- `crosvm` without an AppArmor profile: `VIRTUAL_DEVICE_BOOT_FAILED` on Ubuntu 24.04.

## Not shown

- The microphone.
- A person's OBS over the internet: the stream in these runs was ffmpeg on the host itself, a drawn figure waving and a clock.
- OSLO and the orchestrator driving this phone.
