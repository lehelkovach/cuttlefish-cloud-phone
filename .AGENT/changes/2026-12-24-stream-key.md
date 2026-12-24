# A stream key per use, and "is a stream arriving?"

- **Date:** 2026-12-24
- **What changed:** `POST /ingest/key` sets who may publish to the phone's camera (or nobody) and cuts the current stream; `GET /ingest` says whether a stream is arriving. nginx-rtmp checks every publisher with the Control API (`on_publish`). The README no longer suggests the camera for ID capture.
- **Why:** anyone who found port 1935 could publish to the camera, and an orchestrator that lends a phone needs a key that ends with the lease.
- **Verified by:** `tests/test_ingest_key.py`, including real nginx-rtmp with this repository's config and ffmpeg publishing with a wrong and then the right key. Not verified: on a Cuttlefish host.
- **User or operator action:** none for a phone used by hand (`cam` keeps working until a key is set). The Control API must be running for a publisher to be accepted.
- **Visible to users:** yes
