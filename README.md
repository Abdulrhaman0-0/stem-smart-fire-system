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
Install Raspberry Pi OS 64-bit. Clone the repository (public read access; push requires authorization).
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

## Sharp LED-on experimental test (optional)
The original `sharp` and `all` commands remain unchanged and require the LED driver disconnected or held OFF. The new independent test uses hardware PWM on Pi 5 GPIO18 (physical pin 12), RP1 PWM0 channel 2, with 100 Hz / 320 us nominal pulses. It runs for approximately 30 seconds and disables PWM on normal exit or Ctrl+C/SIGTERM. Never run two tests that use this output concurrently.

Before powering the circuit: verify the 150 ohm resistor, 220 uF capacitor polarity, NPN pinout, 1k base resistor, an additional 10k base-to-ground pull-down, common ground and the A1 voltage divider. Do not use this test without the LED circuit completed. Disconnect the LED driver while configuring PWM and verify the pin waveform with suitable equipment before connecting the sensor.

Add `dtoverlay=pwm,pin=18,func=2` once under the applicable [all] section in /boot/firmware/config.txt (check for conflicting overlays first), then reboot. On Pi 5, verify `pinctrl get 18` reports PWM0_CHAN2. The script detects the RP1 PWM0 controller by its device address and refuses to use an already exported channel.

```bash
cd ~/stem-smart-fire-system
git pull origin main
source .venv/bin/activate
python -m tests.test_hardware sharp
# Ctrl+C; complete and verify the LED circuit before the next command.
sudo .venv/bin/python -m tests.test_sharp_led --confirm-wiring
```

The new test compares LED-off baseline against asynchronous pulse-averaged ADS1115 voltage statistics (mean/min/max). ADS1115 cannot reliably sample at the datasheet's 280 us point. This is a response experiment only, not PM concentration or proof of accurate dust measurement. Physical Pi testing is pending. No pump/buzzer output is driven.

## Phase 2: combined sensor acquisition (outputs deferred)

Team-reported preliminary functional tests covered I2C, ADS1115, DHT22, MQ-2, camera, Sharp optical response and flame (active HIGH). Calibration, synchronized acquisition validation and integrated AI performance remain unverified. The new collector uses a nominal 2.1-second cycle to allow DHT22's minimum two-second sampling interval, and records sequential sensor readings with acquisition duration and per-sensor errors. The Sharp mean/min/peak are asynchronous ADC statistics, not calibrated particulate measurements or interchangeable with the synthetic model's dust voltage.

Run only after verifying the Sharp driver and waveform as described above. Reboot if GPIO18 was returned to ordinary output LOW by the previous test. No actuator is initialized by this collector.

```bash
cd ~/stem-smart-fire-system
git pull origin main
source .venv/bin/activate
sudo .venv/bin/python collect_sensors.py --confirm-wiring --duration 60 --condition normal_air
```

CSV files are written to `data/sensors_<episode_id>.csv` (ignored by Git). Each run receives an episode ID. The condition is an operator note, not a validated fire label. Missing readings remain blank. Use Ctrl+C for longer recordings; `--duration 0` runs until stopped. PWM is disabled and GPIO18 driven low during ordinary cleanup; reboot before the next run if the mux is no longer PWM0_CHAN2.

### Reserved actuator pins (test later)

BCM22 green (physical 15), BCM23 yellow (16), BCM24 red (18), BCM26 blue FAULT (37), BCM25 buzzer (22), BCM27 relay (13). Each LED uses its own 330 ohm series resistor. Verify module supply voltage, trigger polarity, GPIO current and inactive bias. The isolated test is `python -m tests.test_actuators leds`; buzzer/relay require explicit polarity, and the relay must have its load disconnected. Do not connect or automate a pump until separate safe demonstration testing is complete.

## Phase 3: original sensor AI v1 (experimental)

Transfer the original team package `smartfire_ai_v1.zip` to the Pi and extract its `ai/` directory and `requirements-ai.txt` into the repository root (do not overwrite other project files). The adapter verifies the exact original model SHA-256 before loading. Install the supplied pinned requirements in the existing venv. The model artifact is not stored in this Git repository.

```bash
python -m pip install -r requirements-ai.txt
# Existing CSV, offline:
python sensor_ai.py data/sensors_EXAMPLE.csv --experimental-dust-proxy
# Live (PWM overlay restored, driver verified, no actuator):
sudo .venv/bin/python collect_sensors.py --confirm-wiring --duration 60 --condition normal_air --sensor-ai --experimental-dust-proxy
```

The experimental opt-in maps Sharp estimated AO peak to the original dust voltage feature; this is an unvalidated proxy, not a calibrated equivalent. MQ-2 is passed as estimated AO, flame as verified active-HIGH flag. No clipping, fabricated values, or changes to the original model thresholds/features. Out-of-domain readings or irregular sample intervals reset the original predictor as implemented in its package. Each CSV AI result has `sensor_ai_input_validated=False`; no downstream logic may treat the candidate as verified safety status. Without the explicit proxy option, the adapter reports FAULT instead of supplying incompatible dust inputs. Risk scores are uncalibrated classifier outputs. Original synthetic examples passed in the build environment; Pi integration and physical detection accuracy remain untested.

## Phase 3c: adaptive sensor AI (experimental)

The original ZIP is now tracked in the repository. Train two matching models
using the same episode split and synthetic temperature/gas augmentation:

```bash
cd ~/stem-smart-fire-system
git pull origin main
source .venv/bin/activate
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python sensor_ai_adaptive.py --train smartfire_ai_v1.zip
```

This writes `ai/fire_model_adaptive.joblib` and
`ai/fire_model_adaptive_full.joblib` plus separate JSON metrics.
Both adaptive models now train on complete 5-sample windows (retrain after updating; older 10-sample bundles are rejected). The fallback model excludes
Sharp. The full model includes the unvalidated estimated AO peak proxy.
The fallback continues when Sharp is missing or outside the full model's
training range. Sharp re-enters inference only after five consecutive valid
samples, without clearing the fallback history. An out-of-range high reading
remains visible in the CSV and is not evidence that the environment is safe.
Core sensor faults and sampling gaps retain the existing guard.

After verifying the Sharp circuit and restoring GPIO18 PWM mux (reboot if needed):

```bash
sudo .venv/bin/python collect_sensors.py --confirm-wiring --duration 120 --condition normal_air --sensor-ai-adaptive
```

The terminal and CSV identify the selected model and Sharp status. The scores
are advisory, not validated fire probabilities. A NORMAL fallback result is
not an all-clear; no actuator is controlled by this collector. The
synthetically held-out complete-window metrics are not directly comparable
to V1's all-sample metrics, and no real-world accuracy has been established.

## Phase 4: integrated ONNX vision + adaptive sensor AI + fusion

The team reported better qualitative ONNX camera performance than the older
PyTorch model. ONNX is the selected demonstration backend; comparative
accuracy and throughput have not yet been measured. Keep the legacy PT
worker for comparison, but never run both camera workers simultaneously.

The ONNX worker uses the already downloaded checksum-verified model and the
existing 0.35 detection threshold, confirms visual fire on two consecutive
frames and clears on three misses. Its atomic status file carries capture
and publication monotonic timestamps. Fusion rejects stale vision after
six seconds and preserves existing alerts on unavailable data.

```bash
cd ~/stem-smart-fire-system
git pull origin main
.venv/bin/python -m unittest tests.test_fusion tests.test_onnx_fusion -v
```

Restore the PWM pin mux by rebooting if needed. Verify wiring first.
Run in two terminals on the same Pi:

```bash
# Terminal 1
cd ~/stem-smart-fire-system
.vision-venv/bin/python -m vision.onnx_worker --source 0 --show
```

```bash
# Terminal 2
cd ~/stem-smart-fire-system
sudo .venv/bin/python collect_sensors.py --confirm-wiring --duration 0 --sensor-ai-adaptive --fusion
```

Test normal air after warmup, then display fire/smoke videos on a screen,
remove the videos and observe recovery, and stop the camera worker to
observe FAULT (or retained previous alert with degraded status). Use the
offline tests for direct-flame priority and simultaneous positive AI
sources; do not create actual fires or release combustible gases. A display
test is not a validated physical fire trial. CSV captures per-sample sensor
and fusion decisions. No LEDs, buzzer, relay or pump are driven in this
phase. The reserved blue FAULT LED uses BCM26, physical 37, with a 330 ohm
series resistor. Output integration is deferred.

## Phase 5: integrated demonstration indicators

With the verified kernel DHT overlay, restored PWM mux, verified LED wiring
and pump/relay disconnected, run:

```bash
.venv/bin/python -m unittest tests.test_fusion tests.test_onnx_fusion tests.test_indicators -v
bash run_demo.sh --buzzer-active high
# LEDs-only diagnostic: bash run_demo.sh
```

The launcher runs the camera as the ordinary desktop user and the collector
with sudo, using a private temporary status directory. It preserves the
two CPU affinity groups and 3 FPS cap. Ctrl+C stops the demo; normal cleanup
turns off the initialized indicators. Restore GPIO18 PWM mux (reboot if
needed) before restarting. NORMAL is green, WARNING yellow, FIRE red with
optional buzzer, FAULT/WARMUP blue. A retained hazard may also display blue
when core data is missing. Sharp-only fallback does not turn on blue.
No relay or pump output is initialized. This is a supervised experimental
school prototype, not an independent certified fire alarm.

### Stable Prototype V1 — team acceptance (2026-12-12)

The team confirmed the integrated camera, adaptive sensor inference, fusion,
LED indicators and active-HIGH buzzer worked satisfactorily in its live demo.
The accepted launch command is `bash run_demo.sh --buzzer-active high`.
Keep the five-sample adaptive models, kernel DHT backend, ONNX 320 input,
0.35 vision confidence threshold and 3 FPS cap unchanged for the next phase.
This is qualitative team-reported functional acceptance, not measured
real-world detection accuracy, endurance certification or elimination of
all intermittent sensor faults. Keep the relay/pump isolated. Next phase:
Firebase telemetry and dashboard integration, followed by Telegram alerts.

## Phase 6: fail-safe pump relay software integration

The relay output is BCM27 (physical pin 13). The new `pump_relay.py`
controller is disabled by default and does not open the GPIO unless explicitly
enabled. When enabled, it requests pump ON only for the fused `FIRE` state;
`NORMAL`, `WARNING`, `FAULT`, `WARMUP`, unknown states and shutdown all
request OFF. The relay input was confirmed by the team as active-HIGH: BCM27 at about
3.0–3.3V activates the relay; LOW (0V) deactivates it. The software therefore
uses `active_high=True` when launched with `--pump-relay-active high`.

Hardware-free tests:

```bash
.venv/bin/python -m unittest tests.test_pump_relay -v
```

The integrated launcher passes its extra arguments to `collect_sensors.py`.
The relay polarity has been reported as active-HIGH by the team. After
confirming the Pi-side wiring and the relay's OFF behavior during boot, use:

```bash
bash run_demo.sh --enable-pump --pump-relay-active high
```

This enables the pump output only for a fused FIRE decision. The standard
launcher remains pump-disabled unless these flags are supplied. Do not test with an actual
fire or combustible gas. This is a supervised school demonstration, not a
certified fire alarm or automatic suppression system.


## Phase 7: Firebase Realtime Database telemetry

Install the optional cloud dependency in the existing Pi environment:

```bash
cd ~/stem-smart-fire-system
.venv/bin/pip install -r requirements-cloud.txt
cp .env.example .env
mkdir -p secrets
```

Fill `.env` with the Firebase Realtime Database URL and the path to the
Firebase Admin service-account JSON. Place that JSON at the configured local
path under `secrets/`. Never commit either file; both are excluded by
`.gitignore`. Use the database URL shown by the Firebase console.

Enable telemetry on the integrated launcher with:

```bash
bash run_demo.sh --buzzer-active high --firebase-sync
```

The collector writes a durable local SQLite outbox first. A background worker
uploads each row without blocking sensor acquisition or local fusion. Failed
uploads remain queued and retry when connectivity returns. Firebase stores:

- `devices/{device_id}/latest`: most recent sensor, AI and fusion row.
- `devices/{device_id}/readings/{record_key}`: historical telemetry.
- `devices/{device_id}/events/{record_key}`: state-change events only.

The default device ID is `raspberry-pi-5`; override it with
`SMARTFIRE_DEVICE_ID` in `.env`. The web dashboard is not part of this
phase yet. Do not enable public database writes; the future dashboard should
use read-only access with an appropriate authentication/rules setup.


## Phase 8: Telegram state-change alerts

The optional Telegram sender watches fused state transitions. It sends
notifications for WARNING, FIRE and FAULT, and a recovery message when the
system returns to NORMAL after an alert. Repeated samples in the same state
do not generate repeated messages. Messages are stored in a local SQLite
outbox and sent by a background thread; a network/API failure does not stop
sensor acquisition or local outputs.

Create a bot with Telegram's BotFather, start a conversation with it, and
place the bot token and destination chat ID in the local `.env` file:

```dotenv
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

Do not paste the token into GitHub or commit `.env`. Enable alerts on the
integrated launcher with:

```bash
bash run_demo.sh --buzzer-active high --telegram-alerts
```

Hardware-free transition tests:

```bash
.venv/bin/python -m unittest tests.test_telegram_alerts -v
```

Telegram alerts are advisory. They are not a replacement for local indicators
or direct observation of the prototype.
