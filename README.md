# STEM Smart Fire System

**Current milestone:** Raspberry Pi 5 setup and independent hardware diagnostics. The full AI, dashboard, and response controller are intentionally deferred until the hardware tests pass.

## Hardware inventory (reported purchased)
- Raspberry Pi 5, **4 GB RAM**
- microSD card, USB card reader, micro-HDMI cable
- Official/compatible 5.1 V / 5 A USB-C PSU (verify label), Raspberry Pi cooling
- **BME280** temperature / humidity / pressure sensor
- **ADS1115** 16-bit I2C ADC
- **MQ-2** gas/smoke response sensor
- **Sharp GP2Y1014AU0F** optical dust sensor
- IR flame sensor
- Active buzzer module, assorted resistors
- **2 × NPN transistors** (verify their printed part number and pinout)
- Mini 3–5 V DC water pump, tubing and separate regulated supply
- 1-channel relay module, 5 V fan
- Breadboards and jumper wires

**Verify before camera testing:** Raspberry Pi 5-compatible camera or Linux-compatible USB webcam, with correct CSI ribbon cable if applicable. A micro-HDMI cable is for monitor output, **not a camera cable**.

## Safety notes before wiring
- Pi GPIO and an ADS1115 powered at 3.3 V **must never see a 5 V signal**. Use appropriately designed voltage dividers / level conditioning; check with a multimeter.
- Keep BME280/ADS1115 I2C pull-ups at 3.3 V.
- MQ-2 normally needs 5 V for its heater; condition its analog output before ADS1115. Readings are uncalibrated, not ppm.
- Verify flame module D0 voltage before connecting to GPIO17.
- Sharp GP2Y1014AU0F requires a correctly wired LED driver, typically 150 Ω and 220 µF per datasheet, **plus precise LED pulse/ADC timing**. ADS1115 does not reliably capture Sharp's nominal 280 µs sample point. The included sharp test is only a voltage diagnostic, **not a validated dust measurement**.
- NPN transistors must be identified and their pinout checked; the tests **do not** drive Sharp's LED yet.
- Do **not** connect the water pump, relay coil or buzzer directly to GPIO if their current/voltage exceeds GPIO limits. No actuator output is enabled in these diagnostics.
- Keep water away from electrical equipment and never use actual fire for project tests.

## GPIO wiring overview (BCM)
| Part | Raspberry Pi connection |
|---|---|
| BME280 SDA / SCL | GPIO2 (physical pin 3) / GPIO3 (physical pin 5) |
| BME280 VCC / GND | 3.3 V / GND (confirm breakout supports 3.3 V) |
| ADS1115 SDA / SCL | GPIO2 / GPIO3 |
| ADS1115 VDD / GND | 3.3 V / GND |
| MQ-2 AO | Through safe voltage conditioning to ADS A0 |
| Sharp VO | Through safe voltage conditioning to ADS A1; diagnostic only |
| IR flame D0 | GPIO17 (physical pin 11); **3.3 V max** |
| Camera | Raspberry Pi 5 CSI interface with correct ribbon, or USB |

Sharp LED-drive circuit is pending design verification: no GPIO pin is assigned to it yet.

## Install Raspberry Pi OS and clone
Flash **Raspberry Pi OS (64-bit)** using [Raspberry Pi Imager](https://www.raspberrypi.com/software/). Enable Wi-Fi and SSH during imaging. Boot and enter:

```bash
sudo apt update
sudo apt install -y git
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
```

## Run each hardware test independently
**Do not run a test until that device's electrical interface has been verified.**

```bash
python -m tests.test_hardware bme280
python -m tests.test_hardware ads1115
python -m tests.test_hardware mq2
python -m tests.test_hardware flame
python -m tests.test_hardware sharp
python -m tests.test_hardware camera
```

Press **Ctrl+C** to stop streaming tests. Camera saves a picture to `/tmp/smartfire-camera-test.jpg`.

- `bme280`: temperature, humidity, pressure.
- `ads1115`: basic ADC A0 voltage.
- `mq2`: **raw ADC voltage only**; no calibrated smoke/ppm estimate.
- `flame`: digital state (module logic/polarity must be tested).
- `sharp`: **uncalibrated voltage**; LED drive is not included, therefore the reading does **not** establish PM level.
- `camera`: verifies still-image capture only after camera is installed.

## Phase-1 pass criteria
- [ ] Pi boots with reliable power, Wi-Fi, SSH, and cooling
- [ ] I2C sees BME280 (typically 0x76/0x77) and ADS1115 (usually 0x48)
- [ ] BME280 outputs sensible live temperature and humidity
- [ ] ADS1115 provides safe/valid readings
- [ ] MQ-2 output is recorded after proper warm-up and conditioning
- [ ] Flame module logic and 3.3 V compatibility verified
- [ ] Sharp electrical/driver/timing problem solved before using as dust sensor
- [ ] Camera captures a test photo (once installed)
- [ ] Wiring photos and calibration notes saved to project logbook

## Later phases (not implemented)
Once all hardware tests pass: sensor logging CSV, matching training datasets/feature selection, Random Forest and YOLO, integrated state decision logic (Safe/Warning/Fire/Fault), pump/buzzer simulation with safe external drivers, local dashboard and cloud telemetry, calibration and validation reports.

This project is an educational prototype and not a certified fire detection or suppression system.
fatmaaa