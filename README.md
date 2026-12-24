# cuttlefish-cloud-phone

An Android phone in the cloud whose **camera and microphone show a live stream you
publish from OBS**. It is Google's Cuttlefish virtual device (a KVM VM) on a Linux
host, with an ingest path OBS → RTMP → nginx-rtmp → FFmpeg → the phone's virtual
camera and microphone. An HTTP **Control API** drives the phone: screen, taps,
text, apps, UI tree and logs.

Use it when an app needs a working camera: video calls, QR scanning,
document scanning, AR, app testing and demos. It is not for passing an identity,
face or liveness check with a stream. If you need Google Play instead, use
[redroid-cloud-phone](https://github.com/lehelkovach/redroid-cloud-phone).

## Why there are two phone images

| | redroid-cloud-phone | cuttlefish-cloud-phone (this repo) |
|---|---|---|
| What it is | Android in a Docker container (Redroid) | Android in a KVM VM (Cuttlefish) |
| Google Play | Yes (MindTheGapps baked into the image) | No: Cuttlefish does not take GApps reliably |
| Camera / microphone | No working camera HAL | Yes, fed from OBS over RTMP |
| Host | Any arm64 or x86 Linux with `binder_linux` (OCI A1 works) | A host with KVM |
| Start time, density | Seconds; several per host | Minutes; one or two per host |

Both expose the same Control API, so a client (OSLO, a test, your agent) does not
care which one it is talking to. Choosing between them, leasing a phone to one user
and routing requests to it is the job of
[oslo-orchestrator](https://github.com/lehelkovach/oslo-orchestrator).

## Quick start

Offline (no phone, no cloud account), check that everything builds:

```bash
git clone https://github.com/lehelkovach/cuttlefish-cloud-phone.git
cd cuttlefish-cloud-phone
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
./cloud-phone test --coverage --fail-under 70
```

On a KVM host (Ubuntu 22.04+, x86_64 or arm64 with nested virtualisation):

```bash
sudo ./scripts/install-cuttlefish-cloud-phone.sh --help     # read the options first
sudo ./scripts/install-cuttlefish-cloud-phone.sh            # Cuttlefish, nginx-rtmp, bridge, Control API
./cloud-phone verify-ingest --local
```

Or create an OCI host and install in one step: `./cloud-phone deploy --help`.
The full walk-through, including what you must supply (Cuttlefish host packages,
an Android image, OCI details), is in
[docs/cuttlefish-ingest.md](docs/cuttlefish-ingest.md).

Then point OBS at server `rtmp://<host>/live` with stream key `cam` and check it end to
end with [docs/OBS-E2E.md](docs/OBS-E2E.md).

## Driving the phone

```bash
TOKEN=$(sudo cat /etc/cloud-phone/control-api.env | sed -n 's/^API_TOKEN=//p')
curl -s http://<host>:8080/health
curl -s -H "Authorization: Bearer $TOKEN" http://<host>:8080/device/screenshot -o screen.png
curl -s -H "Authorization: Bearer $TOKEN" -X POST http://<host>:8080/ui/command \
     -H 'Content-Type: application/json' -d '{"action":"tap","x":540,"y":1200}'
```

Every endpoint, with request and response shapes: [docs/api/control-api.md](docs/api/control-api.md).
`scripts/control-client.py` is a small Python client.

## For AI agents

Start with [AGENTS.md](AGENTS.md) (rules, test gate, authority) and
[.AGENT/RUNBOOK.md](.AGENT/RUNBOOK.md) (commands, logs). The Control API is the
only interface an agent needs: `GET /health` says what the phone can do
(`runtime`, `gapps`, camera sinks); `GET /device/ui` returns the accessibility tree
to choose targets from; `GET /logs?type=API,ADB,CMD` shows what happened. Android's
own log is `adb logcat` on the host.

## Documentation

| Page | For |
|---|---|
| [docs/cuttlefish-ingest.md](docs/cuttlefish-ingest.md) | Deploying, ports, the bridge, golden images, release checklist |
| [docs/OBS-E2E.md](docs/OBS-E2E.md) | Checking OBS → phone camera end to end |
| [docs/api/control-api.md](docs/api/control-api.md) | The HTTP API |
| [docs/configuration.md](docs/configuration.md) | Every environment variable, where it is read |
| [docs/logging.md](docs/logging.md) | Log format, labels, levels, reading logs at runtime |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Known failures and fixes |
| [SECURITY.md](SECURITY.md) | Ports, tokens, what to firewall |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Tests, the test ladder, making a change |
| [docs/archive/](docs/archive/) | Design history of the camera stack |

## History

This repository was split out of redroid-cloud-phone on 2026-12-17 with its git
history, so `git log` and `git blame` still show who wrote what. See
[CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE).
