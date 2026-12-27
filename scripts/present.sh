#!/bin/bash
# Open the race page. Joins the car's Wi-Fi when the car is on.
#   scripts/present.sh                 drive the car
#   scripts/present.sh --replay-only   no car needed
#   RACE_CONFIG=config/white_mat.first_lap.json scripts/present.sh
#                                      steering that finished the first lap
cd "$(dirname "$0")/.." || exit 1
SSID=${CAR_SSID:-WL_FPV_CAR_99122235}
CONNECTION=${CAR_CONNECTION:-rc-car}
PORT=${PORT:-8000}
RUN_SECONDS=${RUN_SECONDS:-61.5}   # includes about 1.5 s of camera start-up
export RACER_WEB_TOKEN=${RACER_WEB_TOKEN:-$(python3 -c 'import secrets; print(secrets.token_hex(16))')}

# Replays runs/drives/best if you have linked one, otherwise the latest run.
replay=${REPLAY:-$(ls -d runs/drives/best/original.mp4 runs/drives/2*/original.mp4 2>/dev/null | { read -r first; last=$first; while read -r x; do last=$x; done; [[ $first == *best* ]] && echo "$first" || echo "$last"; })}
args=(serve --serve-mode car --arm --config "${RACE_CONFIG:-config/white_mat.json}" --car-config config/car.white_mat.json
      --seconds "$RUN_SECONDS" --output runs/drives --port "$PORT")
[[ -f $replay ]] && args+=(--replay "$replay")

on_car() { ip -4 -br addr | grep -q ' 172\.16\.11\.' && ping -c1 -W2 172.16.11.1 >/dev/null; }
if [[ $1 != --replay-only ]]; then
    echo "Looking for the car. Switch it on."
    for _ in $(seq 60); do
        on_car && break
        nmcli -t -f SSID dev wifi list --rescan yes 2>/dev/null | grep -qxF "$SSID" && nmcli -w 12 con up "$CONNECTION" >/dev/null 2>&1
        sleep 1
    done
    if on_car; then echo "Connected to the car."; else echo "Car not found. The page will open, but only replay will work."; fi
fi
url="http://127.0.0.1:$PORT/#token=$RACER_WEB_TOKEN"
[[ $NO_BROWSER ]] || (sleep 1.5; xdg-open "$url" >/dev/null 2>&1) &
echo "Page: $url"
echo "Press Ctrl+C here to stop the car and close."
exec .venv/bin/racer "${args[@]}"
