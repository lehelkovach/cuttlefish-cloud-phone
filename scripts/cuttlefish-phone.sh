#!/bin/bash
# cuttlefish-phone.sh
# Start and stop the one Cuttlefish phone of this host. Settings come from the
# environment (/etc/default/cuttlefish-cloud-phone in the systemd unit).
#
# Usage:
#   ./scripts/cuttlefish-phone.sh start    start the phone, or make it if there is none, and wait until it is up
#   ./scripts/cuttlefish-phone.sh stop     stop it; its apps and data stay
#   ./scripts/cuttlefish-phone.sh status   one word: none, stopped, booting or up
#   ./scripts/cuttlefish-phone.sh erase    stop it and DELETE its apps and data (for making a golden image)
#   ./scripts/cuttlefish-phone.sh print    the command that makes a phone
#
# Settings:
#   CF_USER      the Linux user it runs as (default ubuntu)
#   CF_DIR       the phone image (default /home/$CF_USER/cf)
#   CF_CPUS      processors of the phone (default: all but two, at least 2)
#   CF_MEMORY_MB memory of the phone (default 8192)
#   CF_MEDIA     its camera, from cuttlefish-camera-feed.sh --print-media-flag (default none)
#   ADB_CONNECT  its adb address (default 127.0.0.1:6520)

set -euo pipefail

CF_USER="${CF_USER:-ubuntu}"
CF_DIR="${CF_DIR:-/home/$CF_USER/cf}"
CF_MEMORY_MB="${CF_MEMORY_MB:-8192}"
ADB_CONNECT="${ADB_CONNECT:-127.0.0.1:6520}"
CF_MEDIA="${CF_MEDIA:-}"
BOOT_SECONDS="${CF_BOOT_SECONDS:-240}"
if [[ -z "${CF_CPUS:-}" ]]; then
    CF_CPUS=$(( $(nproc) - 2 )); (( CF_CPUS >= 2 )) || CF_CPUS=2
fi

say() { echo "[cuttlefish-phone] $*"; }
die() { echo "[cuttlefish-phone] ERROR: $*" >&2; exit 1; }
[[ "$CF_CPUS" =~ ^[0-9]+$ && "$CF_MEMORY_MB" =~ ^[0-9]+$ ]] || die "CF_CPUS and CF_MEMORY_MB must be whole numbers"

# Cuttlefish does not remember these: a bare 'cvd start' brings the phone back without its camera.
FLAGS=("--cpus=$CF_CPUS" "--memory_mb=$CF_MEMORY_MB" --gpu_mode=guest_swiftshader --report_anonymous_usage_stats=n)
[[ -n "$CF_MEDIA" ]] && FLAGS+=("--media=$CF_MEDIA")
CREATE=(cvd create "--product_path=$CF_DIR" "--host_path=$CF_DIR" "${FLAGS[@]}")
START=(cvd start "${FLAGS[@]}")

as_user() {
    if [[ "$(id -un)" == "$CF_USER" ]]; then (cd ~ && "$@"); else (cd / && sudo -n -H -u "$CF_USER" "$@"); fi
}
on_phone() { timeout 30 adb -s "$ADB_CONNECT" shell "$@" </dev/null 2>/dev/null | tr -d '\r'; }
exists() { as_user cvd fleet 2>/dev/null | jq -e '[.groups[]?.instances[]?] | length > 0' >/dev/null 2>&1; }
up() {
    timeout 10 adb connect "$ADB_CONNECT" >/dev/null 2>&1 || true
    [[ "$(on_phone getprop sys.boot_completed || true)" == 1 ]]
}

wait_up() {
    local end=$(( SECONDS + BOOT_SECONDS ))
    while (( SECONDS < end )); do up && return 0; sleep 2; done
    return 1
}

# Android shows its lock screen after every boot, a little after it says it has booted,
# and an app opened behind it is not seen.
unlock() {
    on_phone locksettings set-disabled true >/dev/null || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        on_phone input keyevent KEYCODE_WAKEUP || true
        on_phone wm dismiss-keyguard || true
        sleep 1
        if [[ "$(on_phone dumpsys window policy || true)" == *showing=false* ]]; then return 0; fi
    done
    say "the lock screen may still be showing"
}

# What a new phone needs once: a screen that stays on, and a camera app past its first questions.
prepare_new() {
    on_phone settings put global stay_on_while_plugged_in 7 || true
    local app permission next
    for app in $(on_phone pm list packages com.android.camera2 | sed -n 's/^package://p'); do
        for permission in CAMERA RECORD_AUDIO ACCESS_FINE_LOCATION ACCESS_COARSE_LOCATION; do
            on_phone pm grant "$app" "android.permission.$permission" >/dev/null || true
        done
    done
    on_phone am start -a android.media.action.STILL_IMAGE_CAMERA >/dev/null || true
    for _ in 1 2 3 4 5; do
        sleep 2
        # "Remember photo locations?" and its NEXT button.
        next="$(on_phone 'uiautomator dump /sdcard/.ui.xml >/dev/null && cat /sdcard/.ui.xml; rm -f /sdcard/.ui.xml' \
            | grep -oiE 'text="next"[^>]*bounds="\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]"' | grep -oE '[0-9]+' | tail -4 | xargs || true)"
        if [[ -n "$next" ]]; then
            read -r x1 y1 x2 y2 <<<"$next"
            on_phone input tap $(( (x1 + x2) / 2 )) $(( (y1 + y2) / 2 )) || true
            say "camera app: first question answered"
            break
        fi
    done
    on_phone input keyevent KEYCODE_HOME || true
}

case "${1:-}" in
    start)
        if up; then say "already up"; exit 0; fi
        if exists; then
            say "starting the phone"
            # After a power cut Cuttlefish still lists it as running: stop, then start.
            as_user "${START[@]}" || { as_user cvd stop || true; as_user "${START[@]}"; } \
                || die "the phone does not start. Its data is kept; 'erase' deletes it and the next start makes a new phone"
            wait_up || die "started, but Android was not up after $BOOT_SECONDS s"
            unlock
        else
            say "making the phone"
            as_user "${CREATE[@]}" || die "cvd create failed; see the newest launcher.log under /var/tmp/cvd"
            wait_up || die "made, but Android was not up after $BOOT_SECONDS s"
            unlock
            prepare_new
        fi
        say "up"
        ;;
    stop)
        # To Android, 'cvd stop' is the battery being pulled: write everything to disk first.
        # It keeps new settings in memory for up to some seconds, where sync does not reach them.
        if on_phone true; then sleep 10; on_phone sync || true; fi
        if exists; then as_user cvd stop || say "it was not running"; fi
        say "stopped"
        ;;
    status)
        if ! exists; then echo none; elif up; then echo up
        elif pgrep -u "$CF_USER" -x crosvm >/dev/null; then echo booting; else echo stopped; fi
        ;;
    erase) as_user cvd reset -y; as_user cvd rm >/dev/null 2>&1 || true; say "erased" ;;
    print) echo "${CREATE[*]}" ;;
    --help|-h) sed -n '2,21p' "$0" | sed 's/^# \{0,1\}//' ;;
    *) sed -n '2,21p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac
