# OBS as the phone's camera: what was shown and what was not

- **Date:** 2026-12-24
- **Asked by:** the owner
- **Question:** can a live OBS stream be what an Android phone's camera app shows?
- **Verdict:** yes on the Android emulator, live. For Cuttlefish the feed is built and checked up to the pipe the guest reads; no guest has been booted.

## Shown on the Android emulator (Android 9, no KVM, one container)

- Path: OBS Studio 30.0.2 (real, on a virtual display) → RTMP → nginx-rtmp with this repository's config → ffmpeg → a stand-in `/dev/video0` → the emulator's `webcam0` → the stock Camera2 app.
- The container's kernel has no V4L2, so `/dev/video0` was a small preloaded library that serves frames from a pipe. On a normal Linux host v4l2loopback does that job.
- A clock drawn in OBS read the same or one second earlier on the phone in the three frames compared by eye (n=3; the clock has 1 s steps).
- Restarting OBS: the picture came back with no action on the phone (n=1).
- A test script photographed the phone's screen and asked a vision model whether someone was waving: "not yet" on an empty scene, "waving" 9.6 s after a cartoon person was switched on in OBS (n=1). This was the script, not OSLO.

## Shown for Cuttlefish

- Source read at `google/android-cuttlefish` `2eb3942`: `--media=v4l2_stream_proxy:input_path=PIPE:input_width=W:input_height=H:input_fps=F[:lens_facing=BACK|FRONT]` reads raw yuv420p frames from a named pipe and reopens it at end of file.
- `cuttlefish-camera-feed.sh` with the same OBS stream and a reader that behaves that way, 38 s at 1280x720: 583 whole frames, 0 partial. OBS stopped streaming: card about 11 s after the click; started again: live picture about 9 s after the click (n=1 each). The rate was 15 fps, with OBS and an emulated phone on the same 4 CPUs, so it says nothing about a real host.

## Not shown

- A Cuttlefish guest booting, listing this camera, or previewing it.
- The microphone.

## Next

One x86 KVM host for a few hours: boot the guest with the flag, `dumpsys media.camera`, open the camera app, compare the clock.
