#!/bin/bash
# Record the car's camera with no motor commands. Needs no internet.
# Start this first, then switch the car on: it waits, joins, records and
# returns to the previous Wi-Fi by itself.
#   scripts/record_lap.sh [seconds]     (default 60; press q to stop early)
SSID=${CAR_SSID:-WL_FPV_CAR_99122235}
CONNECTION=${CAR_CONNECTION:-rc-car}
HOST=172.16.11.1
SECONDS_TO_RECORD=${1:-60}
WAIT=${CAR_WAIT:-900}
[[ $SECONDS_TO_RECORD =~ ^[1-9][0-9]*$ ]] || { echo "Seconds must be a whole number"; exit 2; }
cd "$(dirname "$0")/.." || exit 1

say() { echo; echo ">>> $*"; notify-send -u critical -t 5000 "RC car" "$*" 2>/dev/null; }
nmcli -g connection.id con show "$CONNECTION" >/dev/null 2>&1 || { echo "No '$CONNECTION' Wi-Fi profile"; exit 1; }
previous=$(nmcli -t -f NAME,TYPE con show --active | sed -n 's/:802-11-wireless$//p' | head -1)
switched=
restore() {
    trap - EXIT
    [[ $switched && $previous && $previous != "$CONNECTION" ]] || return
    for _ in 1 2 3 4 5; do
        nmcli -w 20 con up "$previous" >/dev/null 2>&1 && { say "Back on $previous"; return; }
        sleep 2
    done
    say "Could not rejoin. Run: nmcli con up '$previous'"
}
trap restore EXIT
trap 'exit 130' INT TERM HUP

say "Waiting for the car. Switch it on now."
deadline=$((SECONDS + WAIT))
until nmcli -t -f SSID dev wifi list --rescan yes 2>/dev/null | grep -qxF "$SSID"; do
    (( SECONDS < deadline )) || { say "The car never appeared"; exit 1; }
    sleep 3
done
say "Car found, joining"
switched=1
joined=
for _ in 1 2 3; do nmcli -w 20 con up "$CONNECTION" && { joined=1; break; }; sleep 2; done
[[ $joined ]] || { say "Could not join the car"; exit 1; }
ready=
for _ in $(seq 15); do timeout 2 bash -c "</dev/tcp/$HOST/554" 2>/dev/null && { ready=1; break; }; sleep 1; done
[[ $ready ]] || { say "The camera did not answer"; exit 1; }

folder=runs/laps/$(date +%Y%m%d-%H%M%S)
mkdir -p "$folder" || exit 1
say "PUSH NOW. Recording $SECONDS_TO_RECORD s, press q to stop"
# Copying the stream keeps full quality; .mkv survives the car dying mid-lap.
ffmpeg -hide_banner -loglevel warning -stats -rtsp_transport tcp -timeout 5000000 \
    -i "rtsp://$HOST/live/ch00_1" -map 0:v:0 -c copy -t "$SECONDS_TO_RECORD" "$folder/original.mkv"
if [[ -s $folder/original.mkv ]]; then say "Saved $folder/original.mkv. Switch the car OFF"; else say "Nothing was recorded. Switch the car OFF"; exit 1; fi
