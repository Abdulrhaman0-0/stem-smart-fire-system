# SmartFire
## Multi-Modal AI-Based Industrial Fire Detection, Monitoring and Response System

**STEM Grade 12 — Semester 1, 2026/2027 | Living technical report | v0.2 | 29 November 2026**

This report documents the intended complete prototype and the current evidence. It is the single working source for the final PDF, poster and portfolio. **Measured** means observed hardware or recorded software results; **Synthetic** means evaluated on simulated data; **Target** means proposed acceptance criterion, not achieved performance; **Pending** means evidence is still required. This educational prototype is not a certified fire detection or suppression system.

## Approved design scope

| Decision | Approved choice |
|---|---|
| Vision detection | Fire and Smoke |
| Prototype coverage | One factory zone |
| Dashboard content | Sensor readings, graphs and alerts |
| Remote notifications | Telegram: Warning, Fire and return to Normal |
| Website access | Public read-only by link, no visitor login |
| Website and report language | English |
| Cloud and vision technologies | Firebase Realtime Database and YOLO |

## 1. Method

### 1.1 Software architecture

The system collects environmental measurements, processes them locally with machine learning, and combines the sensor assessment with visual fire/smoke detection. The local response remains independent of internet availability. Firebase Realtime Database is the selected cloud service, and YOLO is the selected vision model family. The prototype monitors a single factory zone. The English-language website displays live sensor readings, historical graphs and alerts, with no camera stream or factory map in the initial scope. Anyone with the website link can view the demonstration dashboard without signing in. Telegram delivers remote notifications on entry into Warning, entry into Fire, and recovery to Normal.

```mermaid
flowchart TD
  S["DHT22 / MQ-2 / Sharp / IR flame"] --> P["Validation, scaling, temporal features"]
  P --> M["HistGradientBoosting sensor AI"]
  C["USB camera"] --> V["OpenCV + YOLO fire/smoke"]
  M --> F["Local decision and fusion"]
  V --> F
  F --> A["Normal / Warning / Fire / Fault / Warmup"]
  A --> L["LEDs and buzzer"]
  A --> R["Manually enabled pump demonstration"]
  A --> B["Local event log and upload queue"]
  B --> D["Firebase Realtime Database"]
  D --> W["Public read-only web dashboard"]
  A --> T["Telegram Bot API"]
```

| Layer | Selected design |
|---|---|
| Controller and OS | Raspberry Pi 5, Raspberry Pi OS 64-bit |
| Language | Python |
| Sensor ML | scikit-learn HistGradientBoostingClassifier |
| Features | NumPy/Pandas; five raw inputs, 17 model features |
| Vision | YOLO nano variant + OpenCV; exact checkpoint and export backend pending benchmark |
| Vision data | D-Fire proposed; verify license, annotations and split before training |
| Cloud | Firebase Realtime Database (adopted) |
| Website | Firebase-connected HTML/CSS/JavaScript, Chart.js proposed; English; public read-only access by link |
| Notifications | Telegram Bot API; Warning, Fire and recovery-to-Normal transitions |
| Communications | Wi-Fi and HTTPS |
| Offline operation | Local decisions and queued telemetry; retries without blocking sensor loop |
| Logging | Timestamped local CSV / event records |

Sensor updates: nominal two seconds. Camera processing runs independently, with freshness checks on the last result. Cloud uploads and Telegram notifications run asynchronously to the decision loop. Internet loss must not disable local warnings. Secrets must be kept outside the public repository. Public reads are limited to a dedicated, sanitized demonstration telemetry and event branch; device writes require authentication, and all other database paths are denied by default. The public dashboard cannot control the prototype. Do not publish private images, precise addresses, personal information or credentials. Telegram recipients must be authorized.

### 1.2 Hardware architecture

```mermaid
flowchart LR
  DHT["DHT22"] -->|GPIO4| PI["Raspberry Pi 5 / 4 GB"]
  MQ["MQ-2 AO"] --> DIV0["10k/10k divider"] -->|A0| ADC["ADS1115 / 3.3 V"]
  SH["Sharp VO"] --> DIV1["10k/10k divider"] -->|A1| ADC
  ADC -->|I2C GPIO2/3| PI
  FL["IR flame DO"] -->|GPIO17| PI
  PI -->|GPIO18 PWM| DR["NPN LED driver"] --> SH
  CAM["USB webcam"] --> PI
  PI --> OUT["LEDs / buzzer / relay driver"]
  OUT --> PUMP["Low-voltage demonstration pump"]
  PI -->|Wi-Fi| CLOUD["Firebase / Telegram"]
```

| Component | Specification / interface | Status |
|---|---|---|
| Raspberry Pi 5 | 4 GB RAM; 5.1 V / 5 A USB-C supply | Reading tests successful |
| DHT22 | 3.3 V; DATA GPIO4 (physical 7) | Readings observed |
| MQ-2 | 5 V; AO through divider to ADS1115 A0 | Voltage observed; calibration pending |
| ADS1115 | 16-bit ADC; 3.3 V supply; SDA GPIO2 pin 3; SCL GPIO3 pin 5; address 0x48 | Detected and read successfully |
| Sharp GP2Y1014AU0F | 5 V; VO via divider to A1; 150 ohm / 220 uF LED circuit, 2N2222 driver with 1k base and 10k pull-down; GPIO18 pin 12 | LED-off voltage observed; LED-on optical validation pending |
| IR flame module | DO GPIO17 pin 11; 3.3 V-compatible output | Digital reading observed; polarity pending |
| USB webcam | HOOD W501N; /dev/video0 | JPEG capture successful; live video and AI pending |
| Status LEDs | Green, yellow, red; current-limiting resistors | Proposed; final pins pending |
| Buzzer | Compatible driver/interface | Pending |
| Relay and pump | 5 V relay; 3–5 V DC miniature pump | Pending; demonstration only |
| Auxiliary supply | 5 V / 1 A available; check total current and startup load | Pending verification |
| Cooling and storage | Fan and microSD | Available |

All grounds are common when required by signal interfaces; do not parallel independent 5 V supplies. GPIO/ADC inputs must stay within their allowed voltage ranges. Separate pump power, suitable driver, transient protection and a manual enable/stop are required before actuator integration. The Sharp ADC reading is experimental: ADS1115 at 860 SPS cannot guarantee the datasheet's 280 us sampling point. A faster ADC or validated sample-and-hold may be necessary.

### 1.3 Test plan

| ID | Test | Method / acceptance |
|---|---|---|
| T01 | Normal conditions | Stable readings; no fire alert |
| T02 | DHT22 calibration | Compare against reference thermometer and hygrometer |
| T03 | MQ-2 response | Safe approved reference stimulus; baseline, response and recovery |
| T04 | Sharp response | Verify LED waveform, safe particle reference, repeatability |
| T05 | Flame polarity | Controlled IR source; record normal and detected states |
| T06 | ADC calibration | Compare known voltages with multimeter |
| T07 | Sensor fault | Missing/stale readings cause explicit fault, not normal |
| T08 | Sensor AI | Independent labeled replay, per-episode split |
| T09 | Smoldering and fire replay | Evaluate warning/fire transitions and missed detections |
| T10 | Nuisance scenarios | Non-fire aerosol, steam and normal changes; no unnecessary fire alert |
| T11 | Camera capture | Clear continuous video, record frame rate |
| T12 | YOLO fire/smoke | Independent labeled images and videos, including negative examples |
| T13 | Fusion | Compare sensor-only, vision-only and fused decisions on identical cases |
| T14 | Local alarm | Verify LEDs and buzzer on each state |
| T15 | Pump demo | Water-only supervised demo, manual enable, limited duration and stop |
| T16 | Firebase | Read/write telemetry; verify timestamp, freshness and authorization |
| T17 | Website | Live readings, historical graphs and alert history; English; verify public read-only access and rejected anonymous writes |
| T18 | Telegram | Verify Warning, Fire and recovery-to-Normal messages, delivery and duplicate suppression |
| T19 | Zone identity | Check the single configured prototype zone is shown consistently in telemetry and alerts |
| T20 | Network outage | Local processing continues; stale remote display clearly marked |
| T21 | Reconnect | Queue retries and deduplication; no loss or duplicate events |
| T22 | Endurance | Proposed 8-hour operation with faults/restarts logged |
| T23 | End-to-end timing | Record stimulus, detection, local alert, cloud and Telegram timestamps |

Proposed test set: 100 independent binary detection trials (50 positive, 50 negative), plus separate component and connectivity trials. Recorded replay evaluates software; physical validation is separate. Any actual combustion testing requires an approved laboratory and qualified supervision. Do not use a prototype water pump on actual electrical, chemical or oil fires.

## 2. Analysis

### 2.1 Mechanism

The DHT22 provides temperature and humidity; MQ-2 provides a gas-sensitive voltage; Sharp provides an optical particle-response voltage; the flame module provides a binary IR indication. The sensor pipeline validates data, applies the voltage convention, normalizes flame polarity to 1 = detected, and stores ten consecutive samples at two-second intervals. The four continuous channels each add a rolling mean, sample standard deviation and causal difference, giving 5 + 12 = 17 features.

The binary HistGradientBoosting model returns a score for the fire-alarm class. V1 provisional bands are Normal (<0.05), Warning (0.05 to <0.10), Fire (>=0.10). Warning is a score band, not a separately trained class. A full ten-sample buffer is required by the current live implementation; fault and warmup are explicit diagnostic states. These thresholds come from synthetic validation and must be revalidated with real sensor data.

YOLO detects fire and smoke in camera frames and produces class, confidence and bounding box. The exact confidence thresholds, temporal persistence and model size are pending. A proposed fusion policy escalates persistent strong evidence and cross-confirmed warning/smoke; neither missing video nor low sensor confidence is proof of safety. Evaluate alternatives on the same held-out scenarios. Do not assume combining classifiers automatically reduces false alarms. Vision is supplementary and should not block valid local warnings when unavailable.

| State | Proposed local behavior |
|---|---|
| NORMAL | Green LED; no alarm; send recovery notification when returning from Warning or Fire |
| WARNING | Yellow LED; intermittent buzzer; event notification |
| FIRE | Red LED and buzzer; notify; pump demonstration only if manually enabled and interlocked |
| FAULT / WARMUP | Explicit diagnostic status; no unsupported normal/safe claim; no automatic pump activation |

Firebase stores telemetry (device ID, timestamp, zone ID, temperature, humidity, gas voltage, dust voltage, flame state, model scores, final decision, sensor health) and events. Proposed public read-only paths: /public/devices/{device_id}/latest, /public/readings/{device_id}/{reading_id}, /public/events/{event_id}. Private operational records remain outside the public branch. The English website presents live readings, historical graphs, alert history and device online/stale status. It excludes live camera footage and factory maps in the current scope. A single fixed zone identifies the prototype; no GPS or precise fire coordinates are assumed. Telegram alerts carry event ID, state, zone, timestamp, sensor summary and dashboard link. Send once on entering Warning or Fire and on a confirmed return to Normal from either warning state; initial boot, fault, and warmup are not recovery events. Deduplicate and retry notifications without blocking local decisions.

### 2.2 Negative results and 2.3 corrective actions

| Issue | Correction | Evidence/status |
|---|---|---|
| BME280 not detected on Arduino | Replaced with DHT22 | Real Pi readings available |
| Pi has no analog inputs | ADS1115 | I2C address 0x48; A0/A1 reads |
| 5 V analog signals incompatible with 3.3 V ADC | Voltage dividers | Initial readings within operating range; verify across full range |
| ADS.P0 API AttributeError | Numeric ADC channel indices | Subsequent tests ran successfully |
| Local Git repository had no initial commit and pull conflicted | Backup and fresh clone | Setup and corrected code executed |
| Sharp LED initially off | Add transistor, capacitor, resistor and PWM | LED-on test pending |
| ADS1115 conversion slower than Sharp optical pulse | Investigate validated acquisition or faster ADC | Open limitation |
| Initial public dataset experiment had 66.2% fire recall | New synthetic dataset, hardware-matched features and threshold selection | V1 synthetic test recall 98.19%; datasets differ, not a controlled comparison |
| Early feature code could use future values via backward fill | Causal rolling statistics; episode splits | Corrected software design |
| Synthetic sensor ranges not verified | Collect real voltage/response ranges | Pending |
| Camera nuisance detections and processing load | Negative examples, nano model, benchmark | Anticipated issue, not observed yet |
| Network outage and duplicate alerts | Offline queue, event IDs and retries | Proposed, untested |
| Pump interference or startup current | Independent power and protection | Proposed, untested |

### 2.4 Scientific laws and principles

| Law / concept | Expression / application |
|---|---|
| Ohm's law | V = IR; resistor selection |
| Kirchhoff's current law | Sum of currents at a node = 0 |
| Kirchhoff's voltage law | Sum of voltages around a closed loop = 0 |
| Electrical power | P = VI; power supply budget |
| Voltage divider | Vout = Vin × R2/(R1 + R2); equal 10k resistors nominally halve voltage |
| PWM | Duty = Ton/Tperiod × 100; 320 us / 10 ms = 3.2% |
| Light scattering | Sharp infrared illumination and scattered-light response |
| Semiconductor gas response | MQ-2 resistance varies with gas exposure; not selective concentration measurement |
| Infrared radiation | Flame sensor responds to IR, including some non-fire sources |
| Mean | mean = sum(x_i)/n |
| Sample standard deviation | s = sqrt(sum((x_i - mean)^2)/(n - 1)) |
| Causal trend | current value minus oldest available window value |
| Gradient boosting | Sequential trees reduce classification loss |
| Convolution | Spatial feature extraction in vision model |
| IoU | Intersection area / union area of bounding boxes |
| Accuracy | (TP + TN)/(TP + TN + FP + FN) |
| Recall | TP/(TP + FN) |
| Precision | TP/(TP + FP) |
| F1 | 2 × precision × recall/(precision + recall) |
| False positive rate | FP/(FP + TN) |
| Response time | Output timestamp minus defined input/stimulus timestamp |

## 3. Results

### 3.1 Calibration and baseline measurements

These initial observations are not calibration certificates. Reference measurements and repeated trials are required.

| Channel | Observed initial reading | Calibration method / target |
|---|---|---|
| Temperature | 29.0–29.1 °C | Reference thermometer; absolute error <=1 °C (target) |
| Humidity | 38.2–38.3% RH | Reference hygrometer; <=5 percentage points (target) |
| MQ-2 A0 | 0.193–0.197 V | Baseline and repeatability; estimated original AO 0.386–0.394 V if divider ratio is 0.5 |
| Sharp A1, LED off | 0.116–0.135 V | Electrical diagnostic only; optical response pending |
| Flame DO | 0 | Confirm detection polarity and nuisance response |
| ADS1115 | Address 0x48, both channels read | Known voltages vs multimeter; <=2% error at suitable nonzero voltages (target) |
| Camera | JPEG saved successfully | Verify image quality, frame rate and detection |

Calibration record to complete: sensor, reference instrument, test condition, reference value, measured value, signed error, absolute error, repeats, mean, standard deviation, date and evidence. Gas and particle voltages must not be presented as calibrated ppm or PM2.5 without a reference method.

### 3.2 Final integrated-system results

The following are design targets, not observed system results.

| Metric | Target | Actual |
|---|---:|---|
| Binary system accuracy | >=95% | Pending |
| Fire recall | >=96% | Pending |
| False positive rate | <=6% | Pending |
| Mean local response after detectable stimulus | <=5 s (3–5 s planning range) | Pending |
| Sensor update period | 2 s | Configuration only |
| Sensor inference time | <=100 ms | Pending on Pi |
| Camera processing | >=2 FPS | Pending |
| Dashboard refresh | 2–5 s | Pending |
| Cloud upload latency after local decision | <=3 s | Pending |
| Cloud upload success | >=98% | Pending |
| Telegram delivery latency after local decision | <=10 s | Pending |
| Telegram delivery success | >=95% | Pending |
| Single-zone identity | 100% correct | Pending |
| Continuous operation | 8 h | Pending |
| Offline local processing | Functional | Pending integration |

Illustrative acceptance matrix for 100 balanced trials: TN=47, FP=3, FN=2, TP=48. This corresponds to 95% accuracy, 96% recall and 6% FPR; it is a target example, not test data. Log independent trials rather than treating correlated frames or sensor samples as independent incidents. Report decision latency separately from physical sensor response and network delivery.

### 3.3 Sensor AI V1 — synthetic evaluation

Source: team-generated synthetic CSV, SmartFire AI V1 training package (metrics.json). Original 32,823 rows, 185 episodes; resampled from one-second to two-second cadence, 16,450 samples. Five inputs and 17 causal features. Split by episode, stratified by scenario: train 9,845 samples / 111 episodes; validation 3,224 / 37; test 3,381 / 37. Fire threshold 0.10 chosen on validation; warning threshold 0.05.

| Metric | Training* | Validation | Held-out testing |
|---|---:|---:|---:|
| Accuracy | 99.96% | 97.12% | 93.76% |
| Fire recall | 100% | 98.80% | 98.19% |
| Fire precision | 99.90% | 94.48% | 86.89% |
| Fire F1 | 99.95% | 96.59% | 92.19% |
| ROC AUC | 100% | 99.80% | 99.46% |
| FPR | 0.07% | 4.07% | 8.90% |

*Training figures were previously reported from a repeated training run; the saved V1 metrics.json directly records validation and testing, not training. Export the training metrics into the final evidence file before submission.

Held-out fire-threshold confusion matrix (actual rows, predicted columns):

| | No Fire | Fire |
|---|---:|---:|
| No Fire | 1924 | 188 |
| Fire | 23 | 1246 |

At the lower warning-or-fire threshold, held-out binary recall is 98.74% and FPR 11.70%. These results are for generated labeled samples, not real fires or a three-class system. The real sensor voltage convention and Sharp acquisition are still unresolved. A preliminary public Industrial Hall dataset experiment and CSVFit comparison were performed separately; do not mix their scores with V1.

### 3.4 YOLO vision model — adopted design, results pending

| Setting | Design |
|---|---|
| Model | Lightweight YOLO nano; exact version pending |
| Dataset | D-Fire candidate; fire and smoke classes; verify class IDs and license |
| Input | 640 × 640 initial setting, reduce if needed after benchmarking |
| Training | 50–100 epochs as starting plan; early stopping and independent split |
| Deployment | Raspberry Pi 5, local inference; benchmark optimized export |

| Metric | Target | Actual |
|---|---:|---|
| Precision | >=85% | Pending |
| Recall | >=85% | Pending |
| mAP@0.50 | >=85% | Pending |
| mAP@0.50:0.95 | >=55% | Pending |
| Processing time | <=500 ms/frame | Pending |

Do not report mAP as classification accuracy. Report train/validation loss curves, class-level precision/recall, confusion matrix and held-out image/video performance. Compare Sensor AI, YOLO, and fused decisions on the same scenario trials before claiming improvement.

## 4. Design requirements and traceability

Proposed core measurable requirements: accuracy >=95%, local response <=5 s after detectable stimulus, FPR <=6%, fire recall >=96%. Additional communication targets: cloud upload success >=98%, Telegram latency <=10 s. The capstone requires documented calibration, testable hardware/software, dataset and ML evidence, and AI accuracy of at least 80%; meeting a synthetic test score alone does not demonstrate integrated real-world performance.

## 5. Open decisions / evidence checklist

- [ ] Record MQ-2 and LED-on Sharp voltage ranges and their divider convention; confirm flame polarity.
- [ ] Decide final Sharp acquisition method after optical test.
- [ ] Retrain/validate Sensor AI using independent physical measurements; archive training report and model version.
- [ ] Select YOLO nano checkpoint, dataset split and export format; train and benchmark.
- [x] Confirm single-zone prototype; no factory map required.
- [ ] Assign final device ID and zone label.
- [x] Confirm English public read-only website by link; readings, graphs and alerts only.
- [x] Confirm Telegram notifications on Warning, Fire and return to Normal.
- [x] Confirm YOLO detects Fire and Smoke.
- [ ] Configure authorized Telegram recipient chat(s) privately (no credentials in public repo).
- [ ] Finalize LED/buzzer/relay pins, power budget and supervised pump-demo interlock.
- [ ] Configure Firebase restricted public read-only telemetry, authenticated writes and offline upload queue.
- [ ] Implement dashboard, Telegram alerts and fusion; validate all test cases.
- [ ] Fill calibration records and final measured results; export figures and evidence.
- [ ] Review final report and export PDF.

## 6. Evidence and reference register

- Repository: https://github.com/Abdulrhaman0-0/stem-smart-fire-system
- Hardware diagnostics: tests/test_hardware.py, tests/test_sharp_led.py, config.py, README.md.
- Preliminary dataset documentation: datasets/README.md; Industrial Hall https://data.mendeley.com/datasets/yghykzm4km/1
- Team-generated synthetic CSV and SmartFire AI V1 package: archive with metrics.json and model; attach final verified versions to repository or evidence archive.
- D-Fire candidate: https://github.com/gaia-solutions-on-demand/DFireDataset
- Firebase documentation: https://firebase.google.com/docs/database
- Telegram Bot API: https://core.telegram.org/bots/api
- Capstone brief: Grade 12 Semester 1 2026/2027, supplied project PDF.

## 7. Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-11-29 | Initial living report: full architecture, test plan, scientific analysis, observed results, synthetic V1 metrics, targets and pending work; YOLO and Firebase selected. |
| 0.2 | 2026-11-29 | Approved fire/smoke vision scope, single-zone prototype, English public read-only dashboard, readings/graphs/alerts, and Telegram notifications on Warning, Fire and recovery. |
