#!/usr/bin/env bash
# Run the proven camera and sensor environments concurrently, with demo outputs.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
sudo -v
status_dir=$(mktemp -d)
camera_pid=""
cleanup() {
    if [[ -n "$camera_pid" ]]; then
        kill -TERM "$camera_pid" 2>/dev/null || true
        wait "$camera_pid" 2>/dev/null || true
    fi
    rm -rf -- "$status_dir"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
taskset -c 2,3 .vision-venv/bin/python -m vision.onnx_worker \
    --source "${CAMERA_SOURCE:-0}" --show --max-fps 3 \
    --status-file "$status_dir/vision_status.json" &
camera_pid=$!
sudo taskset -c 0,1 .venv/bin/python collect_sensors.py \
    --confirm-wiring --duration 0 --sensor-ai-adaptive --fusion \
    --dht-backend kernel --vision-status "$status_dir/vision_status.json" \
    --indicators "$@"
