#!/usr/bin/env bash
set -euo pipefail
sudo apt update
sudo apt install -y git python3-venv python3-pip python3-dev i2c-tools python3-lgpio libgpiod-dev fswebcam
sudo raspi-config nonint do_i2c 0
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
echo "Setup done. Reboot then activate .venv."
