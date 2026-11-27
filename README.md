# STEM Smart Fire System

## Phase 1: Raspberry Pi 5 sensor diagnostics
Final sensors: DHT22, MQ-2, Sharp GP2Y1014AU0F, IR flame. ADS1115 is the external ADC. Arduino tests were reported successful; Pi tests are pending.

## Wiring (power OFF before connecting)
All GPIO and ADC input voltages must stay within 0–3.3 V. Verify with a meter. Use common ground for external 5 V sensors and Pi, but do not connect external 5 V rail to Pi 5 V rail while using USB-C power.

| Device | Connection |
|---|---|
| DHT22 | 3.3 V physical 1, GND 9, DATA GPIO4 physical 7; 4.7k–10k pull-up to 3.3 V if bare sensor |
| ADS1115 | VDD 3.3 V, GND, SDA GPIO2 pin 3, SCL GPIO3 pin 5, ADDR GND (0x48) |
| MQ-2 | 5 V regulated, common GND, AO through 10k/10k voltage divider to ADS A0, DO unused |
| Flame | 3.3 V supply if module supports it, GND, DO GPIO17 pin 11; confirm DO <= 3.3 V; if 5 V module use suitable digital level converter |
| Sharp | Vcc pin 6 to 5 V, S-GND pin 4 and LED-GND pin 2 to common GND, VO pin 5 through 10k/10k divider to ADS A1. Leave V-LED pin 1 and LED pin 3 disconnected for the current electrical-only test |
| Sharp future LED driver | GPIO18 physical 12 reserved; do not connect until timing/driver circuit is verified |
| USB camera | USB port |

Divider: sensor AO -- 10k -- ADC node -- 10k -- GND. Nominal 5 V becomes 2.5 V. Verify actual voltages before connecting. MQ-2 and Sharp are not calibrated ppm/PM sensors in these diagnostics.

Sharp full optical circuit requires 150 ohm from 5 V to V-LED, 220 uF capacitor between V-LED (+) and LED-GND (-), NPN collector to LED pin 3, emitter to GND, base via 1k from driver; verify transistor pinout. ADS1115 at 860 SPS cannot capture the specified 280 us sample directly. The current code intentionally leaves LED off and reports electrical voltage only, not a functional optical measurement. A validated timed acquisition method is still pending.

## Setup
Install Raspberry Pi OS 64-bit. Clone this private repository using authorized GitHub credentials or SSH.
```bash
git clone https://github.com/Abdulrhaman0-0/stem-smart-fire-system.git
cd stem-smart-fire-system
bash setup_pi.sh
sudo reboot
```
After reboot:
```bash
cd ~/stem-smart-fire-system
source .venv/bin/activate
python -m tests.test_hardware i2c
python -m tests.test_hardware ads1115
python -m tests.test_hardware dht22
python -m tests.test_hardware mq2
python -m tests.test_hardware flame
python -m tests.test_hardware sharp
python -m tests.test_hardware all
python -m tests.test_hardware camera
```
Run separately; Ctrl+C stops streaming. Camera uses /dev/video0 (USB webcam). Sharp and all only report LED-off Sharp voltage. No relay, pump or buzzer is activated. No actual fire tests. Code has not been verified on physical Pi hardware.

## Next phases
Validate readings, solve Sharp acquisition, log synchronized data, train/evaluate sensor AI and YOLO, then implement dashboard and safe demonstration actuators. See datasets/README.md for preliminary research data limitations. This educational prototype is not a certified fire detection or suppression device.
