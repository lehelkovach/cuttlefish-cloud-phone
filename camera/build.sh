#!/bin/bash
# Builds the camera program that shows the stream: Google's emulated Cuttlefish camera
# (Apache 2.0) at a pinned commit, with stream-camera.patch. See docs/cuttlefish-ingest.md.
#
#   camera/build.sh OUTPUT_FILE        needs curl, patch and cargo (Rust 1.89 or newer)
set -euo pipefail

COMMIT=2eb3942aedf18540bd56af57d0a44d5d0884c401
SRC=base/cvd/cuttlefish/host/commands/vhost_user_media
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:?usage: camera/build.sh OUTPUT_FILE}"
OUT="$(realpath -m "$OUT")"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
curl -fsSL "https://codeload.github.com/google/android-cuttlefish/tar.gz/$COMMIT" \
    | tar xz -C "$WORK" --strip-components=1 --wildcards "*/$SRC/*" '*/LICENSE'
cd "$WORK/$SRC"
patch -p1 -s < "$HERE/stream-camera.patch"
cp "$HERE/Cargo.lock" .  # Google's source has none
CARGO_TARGET_DIR="${CAMERA_BUILD_DIR:-$WORK/target}"
export CARGO_TARGET_DIR
cargo test --locked --quiet --release --lib --bins -p emulated_camera -p emulated_camera_mplane
cargo build --locked --quiet --release -p emulated_camera_mplane
install -m 755 "$CARGO_TARGET_DIR/release/emulated_camera_mplane" "$OUT"
strip "$OUT" 2>/dev/null || true
echo "$OUT"
