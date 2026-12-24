#!/bin/bash
# cuttlefish-camera-feed.sh
# OBS RTMP stream -> the Cuttlefish guest's camera, through a named pipe.
#
# The camera program built by camera/build.sh shows a named pipe of raw yuv420p
# frames as the guest's camera (/etc/cuttlefish-camera-stream names the pipe).
# This script keeps that pipe fed: the live stream while OBS publishes, a plain
# "waiting" card when nobody does. It starts again whenever the reader closes
# the pipe or the stream stops.
#
# Usage:
#   ./scripts/cuttlefish-camera-feed.sh [OPTIONS]
#
# Options:
#   --facing back|front     Which camera of the phone (default: back)
#   --pipe PATH             Named pipe, created if missing (default: /run/cuttlefish-camera/<facing>)
#   --width N --height N    Camera size, even numbers (default: 1280 720)
#   --fps N                 Frames per second, whole number (default: 30)
#   --rtmp-url URL          Input (default: rtmp://127.0.0.1/live/cam)
#   --stat-url URL          nginx-rtmp status page (default: http://127.0.0.1:8081/stat)
#   --assume-live           Do not ask nginx whether someone is publishing
#   --owner USER            Give the pipe to this user, the one the phone runs as
#   --print-media-flag      Print the value for Cuttlefish's --media and exit
#   --print-stream-line     Print the line for /etc/cuttlefish-camera-stream and exit
#   --dry-run               Print what would run and exit
#   --help                  Show help

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_TYPE=FFM
if [[ -f "$HERE/lib/log.sh" ]]; then
    # shellcheck source=scripts/lib/log.sh
    source "$HERE/lib/log.sh"
else
    log_info() { echo "[FFM] [INFO] $*" >&2; }
    log_error() { echo "[FFM] [ERROR] $*" >&2; }
fi

FACING="back"; PIPE=""; WIDTH=1280; HEIGHT=720; FPS=30
RTMP_URL="rtmp://127.0.0.1/live/cam"; STAT_URL="http://127.0.0.1:8081/stat"
ASSUME_LIVE=false; ACTION="run"; OWNER=""

die() { log_error "$1"; exit 2; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --facing) FACING="${2:-}"; shift 2 ;;
        --pipe) PIPE="${2:-}"; shift 2 ;;
        --width) WIDTH="${2:-}"; shift 2 ;;
        --height) HEIGHT="${2:-}"; shift 2 ;;
        --fps) FPS="${2:-}"; shift 2 ;;
        --rtmp-url) RTMP_URL="${2:-}"; shift 2 ;;
        --stat-url) STAT_URL="${2:-}"; shift 2 ;;
        --assume-live) ASSUME_LIVE=true; shift ;;
        --owner) OWNER="${2:-}"; shift 2 ;;
        --print-media-flag) ACTION="flag"; shift ;;
        --print-stream-line) ACTION="line"; shift ;;
        --dry-run) ACTION="dry"; shift ;;
        --help|-h) sed -n '2,29p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "Unknown option: $1 (see --help)" ;;
    esac
done

[[ "$FACING" == "back" || "$FACING" == "front" ]] || die "--facing must be back or front"
for n in "$WIDTH" "$HEIGHT" "$FPS"; do
    [[ "$n" =~ ^[1-9][0-9]{0,3}$ ]] || die "--width, --height and --fps must be whole numbers above 0"
done
(( WIDTH % 2 == 0 && HEIGHT % 2 == 0 )) || die "--width and --height must be even"
PIPE="${PIPE:-/run/cuttlefish-camera/$FACING}"
# The camera program splits its line at spaces.
[[ "$PIPE" =~ ^/[A-Za-z0-9._/-]+$ ]] || die "--pipe must be an absolute path of letters, digits, . _ - and /"

if [[ "$ACTION" == "flag" ]]; then
    echo "v4l2_emulated_camera_mplane:lens_facing=${FACING^^}"
    exit 0
elif [[ "$ACTION" == "line" ]]; then
    echo "$WIDTH $HEIGHT $PIPE"
    exit 0
fi

OUT=(-an -sn -dn -pix_fmt yuv420p -f rawvideo -y "$PIPE")
FIT="scale=$WIDTH:$HEIGHT:force_original_aspect_ratio=decrease,pad=$WIDTH:$HEIGHT:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=$FPS"
FF=(ffmpeg -hide_banner -loglevel error -nostdin)
LIVE_IN=(-probesize 32 -analyzeduration 0 -flags low_delay)
[[ "$RTMP_URL" == rtmp://* ]] && LIVE_IN+=(-rw_timeout 5000000)
# Two seconds at a time, so a stream that starts is picked up quickly.
CARD=(-re -f lavfi -i "color=c=0x303038:size=${WIDTH}x${HEIGHT}:rate=$FPS,drawbox=x=iw/4:y=ih/4:w=iw/2:h=ih/2:color=0x9090a0:t=8" -t 2)

if [[ "$ACTION" == "dry" ]]; then
    echo "Live: ${FF[*]} ${LIVE_IN[*]} -i <rtmp url> -vf $FIT ${OUT[*]}"
    echo "Card: ${FF[*]} ${CARD[*]} ${OUT[*]}"
    exit 0
fi

command -v ffmpeg >/dev/null 2>&1 || die "ffmpeg is required"
mkdir -p "$(dirname "$PIPE")"
[[ -p "$PIPE" ]] || mkfifo -m 0660 "$PIPE" || die "could not create the pipe $PIPE"
if [[ -n "$OWNER" ]]; then chown "$OWNER" "$PIPE" || die "could not give the pipe to $OWNER"; fi

publishing() {
    $ASSUME_LIVE && return 0
    local xml
    xml="$(curl -s --max-time 2 "$STAT_URL" 2>/dev/null)" || return 1
    tr -d '\n' <<<"$xml" | sed 's#</stream>#</stream>\n#g' \
        | grep -F "<name>${RTMP_URL##*/}</name>" | grep -q '<publishing/>'
}

CHILD=""
stop() { [[ -n "$CHILD" ]] && kill "$CHILD" 2>/dev/null; exit 0; }
trap stop INT TERM

log_info "camera feed: $FACING camera, ${WIDTH}x${HEIGHT} at $FPS fps, pipe $PIPE"
was=""
while true; do
    if publishing; then
        now="live"; "${FF[@]}" "${LIVE_IN[@]}" -i "$RTMP_URL" -vf "$FIT" "${OUT[@]}" 2>/dev/null &
    else
        now="waiting"; "${FF[@]}" "${CARD[@]}" "${OUT[@]}" 2>/dev/null &
    fi
    CHILD=$!
    [[ "$now" == "$was" ]] || log_info "camera feed: $now"
    was="$now"
    wait "$CHILD" || true
    CHILD=""
    sleep 0.2
done
