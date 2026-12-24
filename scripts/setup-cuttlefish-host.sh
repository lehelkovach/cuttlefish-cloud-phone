#!/bin/bash
# setup-cuttlefish-host.sh
# Make an Ubuntu 24.04 host with /dev/kvm able to run a Cuttlefish phone whose
# camera is the live stream: Google's packages, the sandbox profile Ubuntu
# needs, the camera program (camera/) and a phone image. Run again at any time.
#
# Usage:
#   sudo ./scripts/setup-cuttlefish-host.sh [OPTIONS]
#
# Options:
#   --user NAME            The Linux user the phone runs as (default: ubuntu)
#   --dir PATH             Where the phone image goes (default: <home of the user>/cf)
#   --build BRANCH/TARGET  Phone image (default: aosp-android-latest-release, phone, this CPU)
#   --camera-program FILE  A camera program already built with camera/build.sh
#   --no-camera            Keep Google's own camera program
#   --no-image             Do not fetch a phone image
#   --print                Say what would be used and exit
#   --help                 Show help

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$HERE")"
BIN=/usr/lib/cuttlefish-common/bin
CAMERA_BIN="$BIN/vhu_media_emulated_camera_mplane"

CF_USER="ubuntu"; CF_DIR=""; BUILD=""; CAMERA_PROGRAM=""; CAMERA=true; IMAGE=true; PRINT=false

say() { echo "[cuttlefish-host] $*"; }
die() { echo "[cuttlefish-host] ERROR: $*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --user) CF_USER="${2:-}"; shift 2 ;;
        --dir) CF_DIR="${2:-}"; shift 2 ;;
        --build) BUILD="${2:-}"; shift 2 ;;
        --camera-program) CAMERA_PROGRAM="${2:-}"; shift 2 ;;
        --no-camera) CAMERA=false; shift ;;
        --no-image) IMAGE=false; shift ;;
        --print) PRINT=true; shift ;;
        --help|-h) sed -n '2,21p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "Unknown option: $1 (see --help)" ;;
    esac
done

[[ "$CF_USER" =~ ^[a-z_][a-z0-9_-]*$ ]] || die "--user must be a Linux user name"
[[ "$CF_USER" != root ]] || die "Cuttlefish does not run as root; give another --user"
CF_DIR="${CF_DIR:-/home/$CF_USER/cf}"
[[ "$CF_DIR" =~ ^/[A-Za-z0-9._/-]+$ ]] || die "--dir must be an absolute path of letters, digits, . _ - and /"
case "$(uname -m)" in
    x86_64) CPU=x86_64 ;;
    aarch64|arm64) CPU=arm64 ;;
    *) die "no Cuttlefish image for $(uname -m)" ;;
esac
BUILD="${BUILD:-aosp-android-latest-release/aosp_cf_${CPU}_only_phone-userdebug}"
[[ "$BUILD" =~ ^[A-Za-z0-9._/-]+$ ]] || die "--build must be BRANCH/TARGET or a build number"

if $PRINT; then
    echo "user: $CF_USER"; echo "dir: $CF_DIR"; echo "build: $BUILD"
    echo "camera program: $($CAMERA && echo "${CAMERA_PROGRAM:-built here}" || echo "Google's")"
    exit 0
fi

[[ $EUID -eq 0 ]] || die "run as root (sudo)"
[[ -e /dev/kvm ]] || modprobe kvm_amd 2>/dev/null || modprobe kvm_intel 2>/dev/null || true
[[ -e /dev/kvm ]] || die "/dev/kvm is missing: this machine cannot run virtual machines"
id "$CF_USER" >/dev/null 2>&1 || die "no user $CF_USER on this host"

export DEBIAN_FRONTEND=noninteractive
APT=(apt-get -o DPkg::Lock::Timeout=600 -y -q)

say "Google's Cuttlefish packages"
install -d -m 755 /etc/apt/keyrings
curl -fsSL https://us-apt.pkg.dev/doc/repo-signing-key.gpg -o /etc/apt/keyrings/android-cuttlefish.asc
chmod 644 /etc/apt/keyrings/android-cuttlefish.asc
echo "deb [signed-by=/etc/apt/keyrings/android-cuttlefish.asc] https://us-apt.pkg.dev/projects/android-cuttlefish-artifacts android-cuttlefish main" \
    > /etc/apt/sources.list.d/android-cuttlefish.list
"${APT[@]}" update
"${APT[@]}" install cuttlefish-base cuttlefish-user adb curl jq
usermod -aG kvm,cvdnetwork,render "$CF_USER"

# Ubuntu 24.04 refuses user namespaces to programs without a profile, and the
# phone's virtual machine monitor puts its devices in one. Without this the
# start fails with VIRTUAL_DEVICE_BOOT_FAILED.
if [[ -e /proc/sys/kernel/apparmor_restrict_unprivileged_userns ]]; then
    say "AppArmor profile for crosvm"
    cat > /etc/apparmor.d/cuttlefish-crosvm <<'PROFILE'
abi <abi/4.0>,
include <tunables/global>
profile cuttlefish-crosvm /usr/lib/cuttlefish-common/bin/{,**/}crosvm flags=(unconfined) {
  userns,
}
PROFILE
    apparmor_parser -r /etc/apparmor.d/cuttlefish-crosvm
fi

# The phone's disk is under /var/tmp, where Ubuntu deletes files not used for 30 days.
echo 'x /var/tmp/cvd' > /etc/tmpfiles.d/cuttlefish-phone.conf

if $CAMERA; then
    if [[ -z "$CAMERA_PROGRAM" ]]; then
        say "building the camera program"
        "${APT[@]}" install cargo-1.89 rustc-1.89 gcc patch
        CAMERA_PROGRAM="$(mktemp)"
        PATH="/usr/lib/rust-1.89/bin:$PATH" bash "$PROJECT_ROOT/camera/build.sh" "$CAMERA_PROGRAM"
    fi
    # Diverted, so an update of Google's package does not put its own back.
    dpkg-divert --quiet --local --rename --divert "$CAMERA_BIN.google" --add "$CAMERA_BIN"
    install -m 755 "$CAMERA_PROGRAM" "$CAMERA_BIN"
    say "camera program $(sha256sum "$CAMERA_BIN" | cut -c1-16)"
fi

if $IMAGE; then
    say "phone image $BUILD"
    install -d -o "$CF_USER" -g "$CF_USER" "$CF_DIR"
    sudo -n -H -u "$CF_USER" cvd fetch --default_build="$BUILD" --target_directory="$CF_DIR" --host_substitutions=all
fi
say "done"
