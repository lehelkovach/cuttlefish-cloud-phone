# Cuttlefish camera and mic ingest

A Cuttlefish host is a phone that can receive a live stream. You publish video
and audio from OBS over RTMP, nginx-rtmp receives it, and an FFmpeg bridge
normalises it and splits it into front camera, back camera and microphone
feeds. This runtime does not carry Google Play; use
[redroid-cloud-phone](https://github.com/lehelkovach/redroid-cloud-phone) for that (see the README).

```text
OBS --RTMP--> nginx-rtmp :1935 (app "live", key "cam")
                  |
                  v  rtmp://127.0.0.1/live/cam
        cuttlefish-rtmp-bridge.sh (FFmpeg)
           |               |               |
     front sink       back sink        mic sink
   udp://127.0.0.1:23000  :23001         :23010
           |               |               |
     optional injector commands (you provide)
```

**Current state:** two ways to use the stream.

- **Camera feed:** the stream is the phone's own camera, in every app. See "The
  phone's camera" below. Checked on a real guest (Android 17, OCI E5) on 2026-12-24.
- **Bridge:** splits the stream into front, back and mic feeds for your own
  "injector" commands. See [OBS-E2E.md](OBS-E2E.md) for the live check. The
  microphone still needs one.

## The host

It needs `/dev/kvm`: `test -e /dev/kvm`. On OCI, `VM.Standard.E5.Flex` (AMD) has
it; `VM.Standard.A1.Flex` (Arm) does not. Checked with Ubuntu 24.04 on 4 OCPU / 32 GB.

`sudo ./scripts/setup-cuttlefish-host.sh` does the rest (the installer runs it with
`--setup-host`):

| Step | Why |
|---|---|
| Google's `cuttlefish-base` and `cuttlefish-user` packages | The host tools (`cvd`) |
| An AppArmor profile for `crosvm` | Ubuntu 24.04 refuses user namespaces to programs without one; the phone then fails with `VIRTUAL_DEVICE_BOOT_FAILED` |
| `camera/build.sh`, installed over Google's camera program (kept as `.google`) | The phone's camera shows the stream |
| `/etc/tmpfiles.d/cuttlefish-phone.conf` | The phone's disk is under `/var/tmp`, where Ubuntu deletes files unused for 30 days |
| The phone image, into `/home/ubuntu/cf` | `aosp_cf_x86_64_only_phone-userdebug` of `aosp-android-latest-release` |

`scripts/cuttlefish-phone.sh start|stop|status|erase` is the phone itself, and
`cuttlefish-launch.service` runs it. A start after a stop or a reboot keeps the
phone's apps and data; only `erase` deletes them. Its adb address is `127.0.0.1:6520`.

`scripts/cuttlefish-firewall.sh` runs before each start: port 1935 is open, the
Control API only to private networks (`CF_API_FROM`), and the phone reaches the
internet but no private network and not the cloud's metadata address.

Sizing: the scripts warn below 4 OCPU / 24 GB and use that as the default.

## Deploy

```bash
./cloud-phone deploy --name cuttlefish-source
```

Reuse an existing instance with `--to-instance <IP>`. Other flags (see
`--help`): `--image-id`, `--camera-feed` (default `back`), `--instance-name`
(default `cvd_1`), `--webrtc-port` (default 1443), `--rtmp-url`, `--front-sink`, `--back-sink`,
`--mic-sink`, `--skip-tools-check`, `--dry-run`. OCI prerequisites and
security list rules are in redroid-cloud-phone's
[deploy-oci.md](https://github.com/lehelkovach/redroid-cloud-phone/blob/master/docs/deploy-oci.md#before-you-start) (same OCI setup).

`scripts/install-cuttlefish-cloud-phone.sh` (run as root on the host):

1. Installs nginx with `libnginx-mod-rtmp`, FFmpeg, adb, `qemu-kvm` and
   networking tools with `apt-get`.
2. Replaces `/etc/nginx/nginx.conf` with `config/nginx-rtmp.conf` and disables
   the stock `nginx.service`.
3. Copies scripts to `/opt/cloud-phone-scripts/` and the Control API to
   `/opt/cloud-phone-api/`.
4. Installs and enables `nginx-rtmp.service`, `cuttlefish-launch.service`,
   the camera feed or the bridge, `control-api.service` and
   `cuttlefish-cloud-phone.target`, and writes `/etc/default/cuttlefish-cloud-phone`.
5. With `--setup-host`, prepares the host as above. Fails if `/dev/kvm` or `cvd` is
   missing (unless `--skip-tools-check`), then starts the target.

On 4 OCPU / 32 GB the whole install took about 6 minutes, and the phone was healthy
58 seconds after a reboot (one run each, 2026-12-24).

The deploy script then runs the runtime validation once.

## The phone's camera

```bash
sudo ./scripts/install-cuttlefish-cloud-phone.sh --setup-host --camera-feed back
```

`cuttlefish-camera-feed.service` (in place of the bridge) writes the stream as raw
frames into a named pipe. The camera program reads the pipe named in
`/etc/cuttlefish-camera-stream` (`<width> <height> <pipe>`) and is the phone's only
camera. It is Google's emulated camera with `camera/stream-camera.patch` (Apache 2.0,
like its source); without that file it shows Google's own test scene.

- **Why a patch:** Google's `v4l2_stream_proxy` reads a pipe too, but with this image
  Android lists no camera for it (tried back 1280x720, external 1280x720, back 640x480).
- **Nobody streaming, or OBS stops:** a grey card with a frame.
- **Sizes:** the phone sees one 640x480 camera, so the sides of a 16:9 picture are cut.
- **One camera at a time.** The service feeds one pipe.
- **Known limit:** the phone reports a sensor orientation of 0, so the stock camera app,
  held upright, stretches its preview tall (about 1.8 times). Photos keep their proportions.
  The value is built into the Android image, which has no file to set it.

## Ports on a Cuttlefish host

| Port | Service | Exposure |
|---|---|---|
| TCP 1935 | nginx-rtmp, app `live` | All interfaces. Whoever knows the stream key may publish; until one is set the key is `cam`. Playback only from 127.0.0.1 |
| 127.0.0.1:8081 | nginx HTTP: `/health`, `/stat`, `/stream-status` | Loopback only |
| TCP 8080 | Control API (`control-api.service`) | Private networks only (`CF_API_FROM`); needs its token |
| TCP 1443 | Cuttlefish's web page of the phone's screen | Closed from outside; use an SSH tunnel |
| TCP 6520 | The phone's adb | Closed from outside |
| UDP 23000, 23001, 23010 | Bridge sinks (front, back, mic) | 127.0.0.1 |

The installer writes a random `API_TOKEN` to `/etc/cloud-phone/control-api.env`
(0600). An image made with `prepare-golden-image.sh --platform cuttlefish` holds none:
give each host its own there, for example with cloud-init, or the API does not start.

## Publish from OBS

In OBS, Settings > Stream:

- Service: Custom
- Server: `rtmp://<HOST_IP>/live`
- Stream key: `cam`, until a key is set (next section)

An orchestrator session with `purpose: "camera"` returns the same address in
its `ingest` block (`rtmp_url`, `rtmp_app`, `stream_key`).

## The stream key

`POST /ingest/key` on the Control API sets who may publish: a key of 16 to 128
letters, digits, `-` or `_`, or `null` for nobody. The old key stops working at once
and its stream is cut. Until a key is set, `cam` publishes, so do set one on a host
whose port 1935 is open to the internet:

```bash
KEY=$(openssl rand -hex 16)
curl -s -X POST http://127.0.0.1:8080/ingest/key -H "Authorization: Bearer $API_TOKEN" \
  -H 'Content-Type: application/json' -d "{\"stream_key\":\"$KEY\"}"
```

nginx-rtmp asks the Control API about every publisher (`on_publish`) and names an
accepted stream `cam`, so the feed, the bridge and the status page never see the key.
Only its SHA-256 is stored (`/etc/cloud-phone/ingest-key`, mode 0600) and it is not
logged. If the Control API is down, nobody can start publishing. RTMP itself is not
encrypted: someone on the network path can read the key and the video.

`GET /ingest` says whether a stream is arriving.

## Verify

From your machine:

```bash
./cloud-phone verify-ingest --vm <HOST_IP>
```

This runs two scripts over SSH (`--ssh-user`, default `ubuntu`; `--ssh-key`,
default `~/.ssh/android_arm_cloud_phone_oci`):

1. `cuttlefish-phase1-validate.sh`: `cvd` and `adb` present, instance listed
   in `cvd fleet`, `adb get-state` is `device`, `sys.boot_completed=1`, the
   WebRTC port is listening, and `dumpsys media.camera` reports cameras.
2. `test-cuttlefish-rtmp-bridge.sh`: `ffmpeg`/`ffprobe` present, nginx
   `/health` answers, a generated test stream (`--duration`, default 20 s)
   goes through the bridge, and the front, back and mic sinks contain
   decodable video and audio.

Run either one directly with `--local` on the host or `--vm <IP>` remotely.

## The bridge

`scripts/cuttlefish-rtmp-bridge.sh` is what `cuttlefish-rtmp-bridge.service`
runs. Its defaults come from `/etc/default/cuttlefish-cloud-phone`
(`RTMP_URL`, `FRONT_SINK_URI`, `BACK_SINK_URI`, `MIC_SINK_URI`).

```bash
./scripts/cuttlefish-rtmp-bridge.sh --dry-run          # print the resolved commands

./scripts/cuttlefish-rtmp-bridge.sh \
  --rtmp-url rtmp://127.0.0.1/live/cam \
  --front-sink "udp://127.0.0.1:23000?pkt_size=1316" \
  --back-sink "udp://127.0.0.1:23001?pkt_size=1316" \
  --mic-sink "udp://127.0.0.1:23010?pkt_size=1316" \
  --video-width 1280 --video-height 720 --video-fps 30
```

Other options: `--video-bitrate` (4M), `--audio-rate` (44100),
`--audio-channels` (2), `--audio-bitrate` (128k), `--log-dir`
(`/tmp/cuttlefish-bridge`), `--probe-interval`, `--retry-delay`.

To feed the guest, attach your own commands with `--front-cmd`, `--back-cmd`
and `--mic-cmd`. The placeholders `{FRONT_URI}`, `{BACK_URI}`, `{MIC_URI}`,
`{RTMP_URL}` and `{LOG_DIR}` are replaced before the command runs:

```bash
./scripts/cuttlefish-rtmp-bridge.sh \
  --front-cmd "my_front_injector --input {FRONT_URI}" \
  --mic-cmd "my_mic_injector --input {MIC_URI}"
```

## Golden images and fleets

```bash
COMPARTMENT_ID=<ocid> SSH_KEY_FILE=~/.ssh/android_arm_cloud_phone_oci \
  ./cloud-phone create-golden <HOST_IP> cloud-phone-cuttlefish-v1 cuttlefish

./cloud-phone deploy-golden --platform cuttlefish --image-id <image_ocid> \
  --name cf-1 --wait-check

CUTTLEFISH_GOLDEN_IMAGE_ID=<image_ocid> \
  ./cloud-phone deploy-fleet --platform cuttlefish --count 2 --parallel 2 --verify-ingest
```

For Cuttlefish, `prepare-golden-image.sh` also runs
`cvd stop --clear_instance_dirs` and removes Cuttlefish temp files. Always pass
`--platform cuttlefish`; both deploy commands default to `redroid`.

## Release checklist

- `./cloud-phone verify-ingest --vm <HOST_IP>` passes on a freshly deployed host.
- On the host, `systemctl status cuttlefish-cloud-phone.target` shows all units running.
- Ports 1935 and 8080 are reachable only from addresses you trust.
