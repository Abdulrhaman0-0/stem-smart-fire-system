# SmartFire
## Multi-Modal AI-Based Industrial Fire Detection, Monitoring and Response System

**STEM Grade 12 — Semester 1, 2026/2027 | Living technical report | v0.5 | 29 November 2026**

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
| Vision | YOLO object detection + OpenCV; lightweight model suitable for edge deployment, exact variant not fixed |
| Vision data | D-Fire or equivalent labeled fire/smoke imagery; verify dataset license, annotations and independent split |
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

### 3.1.1 Additional measured baseline diagnostics — 29 November 2026

The team supplied three blocks of Raspberry Pi console logs. Summary statistics below are calculated from the supplied rounded samples; standard deviation is the sample standard deviation (n−1). The blocks are distinct runs; their conditions and timestamps per sample are not known, so do not pool them or infer response time.

| Run / channel | n | Minimum | Maximum | Mean | Sample SD | Unit |
|---|---:|---:|---:|---:|---:|---|
| Standalone Sharp, LED OFF, ADC | 43 | 0.058 | 0.072 | 0.06347 | 0.00378 | V |
| Standalone ADC A0 (MQ-2 channel) | 33 | 0.147 | 0.150 | 0.14806 | 0.00079 | V |
| Standalone ADC A1 (Sharp channel) | 33 | 0.068 | 0.087 | 0.07809 | 0.00528 | V |
| Combined test MQ-2 ADC | 4 | 0.193 | 0.197 | 0.19500 | 0.00183 | V |
| Combined test Sharp, LED OFF ADC | 4 | 0.116 | 0.135 | 0.12350 | 0.00810 | V |
| Combined temperature | 4 | 29.0 | 29.1 | 29.075 | 0.050 | °C |
| Combined humidity | 4 | 38.2 | 38.3 | 38.275 | 0.050 | % RH |
| Combined raw flame DO | 4 | 0 | 0 | 0 | 0 | binary |

With a nominal 1:2 divider, standalone A0 corresponds to an estimated original MQ-2 output of 0.294–0.300 V (mean 0.29612 V); the combined run reported 0.386–0.394 V (mean approximately 0.390 V). The difference between runs is evidence that the normal baseline may vary; neither run defines a full operating range. Standalone A0 peak-to-peak variation was 3 mV, compared with 19 mV on A1. Standalone Sharp LED-off variation was 14 mV peak-to-peak. These quantify short-run stability, not accuracy or calibration error.

**Model compatibility:** V1 synthetic inputs span MQ-2 0.360–2.852 V and Sharp 0.316–2.670 V. If those features use original sensor voltage, the estimated standalone MQ-2 baseline is below the training range. The LED-off Sharp readings also cannot be used as a valid dust feature, even after multiplying by two. Do not clamp or invent values to force them into the model. Record real LED-on response and verify flame polarity; update acquisition, feature ranges and model training as appropriate. A fault or out-of-distribution reading must be flagged explicitly. If reliable Sharp measurements remain unavailable, evaluate and document a separately trained model without Sharp; never silently replace the feature with zero.

**Preliminary video evidence:** Four team videos (733329.mp4, 733328.mp4, 733326.mp4 and 733327.mp4) show bench hardware, a breadboard, Arduino Uno development setup and laptop/serial-output screens; a handheld probe thermometer is visible in 733329.mp4. These support the existence of preliminary sensor experiments only. No reliable paired reference values, synchronized stimulus timestamps, or integrated Pi performance metrics are established by these videos. Arduino was used in preliminary component testing, not the final capstone prototype. Keep the original videos privately with the team's evidence archive.

### 3.1.2 Additional temperature/humidity response observations — 29 November 2026, 01:00

| Log block | Channel | Samples | Min | Max | Mean | Unit |
|---|---|---:|---:|---:|---:|---|
| A | Temperature | 2 | 28.40 | 28.40 | 28.40 | °C |
| A | Humidity | 3 | 39.10 | 39.30 | 39.20 | % RH |
| B | Temperature | 2 | 1.80 | 1.80 | 1.80 | °C |
| B | Humidity | 3 | 13.10 | 13.70 | 13.50 | % RH |
| Unidentified log | Unknown channel | 8 | 3025.09 | 3029.19 | 3028.68 | Unknown |

The two DHT-style logs include an initial humidity-only line; no missing temperature value was imputed. Sensor identity, test conditions and paired reference values have not been independently confirmed. The readings demonstrate observed variation between log blocks, not a calibration error or a validated response-time measurement. The 1.80 °C reading is below the synthetic V1 training temperature range (19.93–52.86 °C); do not force it into the training range. The unidentified sequence (3029.19 repeated seven times and 3025.09 once) is retained for traceability but is excluded from sensor calibration and model training until the sensor, unit and measurement method are confirmed. If a cold-condition test was performed, verify the reading with a reference instrument and avoid condensation on electronics.

### 3.1.3 Calibration completion plan and illustrative acceptance points

| Channel | Suggested reference / stimulus | Acceptance criterion (target) | Current evidence |
|---|---|---|---|
| Temperature | Reference thermometer at approximately 10, 25 and 40 °C | Absolute error <=1 °C | Readings recorded; paired reference absent |
| Humidity | Reference hygrometer at approximately 30, 50 and 70% RH | Absolute error <=5 percentage points | Readings recorded; paired reference absent |
| ADS1115 | Multimeter at ADC input: 0.5, 1.0 and 2.5 V | Absolute relative error <=2% | Stable voltage observed; reference absent |
| MQ-2 | Approved reference stimulus and clean-air baseline after stabilization | Repeatable relative response; proposed <=10% CV at a stable condition | Baseline measured only |
| Sharp | Validated optical acquisition and approved reference particle stimulus | Repeatable relative response; proposed <=10% CV at a stable condition | LED-off diagnostic only |
| Flame DO | Known IR absent/present, repeated 10 trials per condition | All 20 test outputs consistent with verified polarity | Raw zero recorded; polarity unknown |
| Camera | Known labeled fire/smoke/no-fire images and clips | Precision/recall targets in section 3.4 | Still image capture verified |

Example acceptance bounds (not readings): at a 25 °C reference, acceptable sensor output is 24–26 °C; at 50% RH, 45–55% RH; at a measured 1.00 V ADC reference, 0.98–1.02 V. Compute absolute error = |measured - reference|, percentage error = 100 × absolute error / |reference| (nonzero reference), and coefficient of variation CV = 100 × sample SD / |mean| (nonzero mean). Do not infer sensor accuracy from stability or assign units to the unidentified 3029.19 sequence.

### 3.2 Final integrated-system results

The following are engineering planning estimates and proposed acceptance targets, not observed system results. The ranges below are conditional on calibrated sensors, a validated vision model, successful integration and a working network; no statistical forecast or confidence interval can yet be derived from the evidence.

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

**Expected performance (planning scenario):**

| Metric | Expected / planning range | Nominal planning value |
|---|---:|---:|
| Integrated binary accuracy | 90–95% | 95% design goal |
| Fire recall | 90–98% | 96% design goal |
| False positive rate | 5–10% | 6% design goal |
| Mean local decision response after detectable stimulus, warmed-up system | 3–5 s | 4 s |
| Sensor update interval | 2 s configured | 2 s |
| Sensor inference | 10–100 ms budget | 50 ms |
| Camera processing | 2–5 FPS planning range, benchmark required | 2 FPS minimum target |
| Dashboard update | 2–5 s | 3 s |
| Cloud upload delay after decision | 1–3 s with working internet | 2 s |
| Telegram delivery delay after decision | 2–10 s with working internet | 5 s |
| Cloud upload success | 95–99% | 98% target |
| Telegram delivery success | 95–99% | 95% target |

These are illustrative planning assumptions, not predicted probabilities or experimentally estimated ranges. End-to-end detection from ignition is unknown and may be much slower than the local decision target. The initial ten-sample model warmup is approximately 18–20 s at the configured two-second cadence. Network outages may delay remote delivery indefinitely until connectivity returns. A single-zone prototype identifies its configured zone; it does not locate the fire within that zone.

For a transparent timing budget after a detectable input change and completed warmup, a two-second acquisition cycle implies 0–2 s phase wait; a provisional two-cycle confirmation adds about 2 s, plus <=0.1 s inference and local output overhead. A nominal 4 s target is plausible as a planning assumption, not a measured result. Actual sensor dynamics and fusion delays can be longer. A suggested demo identifier is SF-001 / Zone 01; it identifies the monitored area only.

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

*Training figures were independently recalculated on the original training split using the saved V1 model (scikit-learn 1.8.0). Training confusion counts: TN=5855, FP=4, FN=0, TP=3986. Validation and testing are verified against metrics.json. These are synthetic results, not physical-system performance.

Held-out fire-threshold confusion matrix (actual rows, predicted columns):

| | No Fire | Fire |
|---|---:|---:|
| No Fire | 1924 | 188 |
| Fire | 23 | 1246 |

At the lower warning-or-fire threshold, held-out binary recall is 98.74% and FPR 11.70%. These results are for generated labeled samples, not real fires or a three-class system. The real sensor voltage convention and Sharp acquisition are still unresolved. A preliminary public Industrial Hall dataset experiment and CSVFit comparison were performed separately; do not mix their scores with V1.

### 3.4 YOLO vision model — general methodology and expected performance

YOLO (You Only Look Once) is a deep-learning object detection approach that processes camera frames and predicts bounding boxes, object classes and confidence scores. SmartFire will use a lightweight YOLO implementation to identify two visual categories: **Fire and Smoke**. The exact YOLO generation, checkpoint, input size and training settings remain open and will be chosen based on measured Raspberry Pi 5 performance.

A labeled fire/smoke image dataset (D-Fire is a candidate) will provide training examples, with separate validation and testing data and negative images. Preprocessing, augmentation, training and validation will be followed by deployment on the Raspberry Pi. The camera results complement sensor AI in the local fusion engine; no live camera stream is required on the public website.

| Evaluation metric | Proposed target | Evidence |
|---|---:|---|
| Precision | >=85% | Pending |
| Recall | >=85% | Pending |
| mAP@0.50 | >=85% | Pending |
| mAP@0.50:0.95 | >=55% | Pending |
| Processing speed | >=2 FPS | Pending |

These targets are not training results. Report training/validation loss curves, class-specific metrics and independent image/video evaluation after training. mAP is not classification accuracy. No specific YOLO version or achieved score is claimed. Compare sensor-only, vision-only and integrated decisions using identical labeled scenarios before claiming improved performance.

## 4. Design requirements and traceability

Proposed core measurable requirements: accuracy >=95%, local response <=5 s after detectable stimulus, FPR <=6%, fire recall >=96%. Additional communication targets: cloud upload success >=98%, Telegram latency <=10 s. The capstone requires documented calibration, testable hardware/software, dataset and ML evidence, and AI accuracy of at least 80%; meeting a synthetic test score alone does not demonstrate integrated real-world performance.

## 5. Open decisions / evidence checklist

- [x] Record preliminary MQ-2, ADC and Sharp LED-off baseline statistics from supplied console logs.
- [ ] Record full MQ-2 and LED-on Sharp response ranges and their divider convention; confirm flame polarity.
- [ ] Decide final Sharp acquisition method after optical test.
- [ ] Retrain/validate Sensor AI using independent physical measurements; archive training report and model version.
- [ ] Select YOLO nano checkpoint, dataset split and export format; train and benchmark.
- [x] Confirm single-zone prototype; no factory map required.
- [ ] Confirm proposed device ID SF-001 and zone label Zone 01.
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
- Team console logs supplied 29 November 2026: 43 standalone Sharp readings, 33 paired ADC readings, 4 combined readings; statistics in section 3.1.1.
- Four team bench-test videos, supplied 29 November 2026; retain privately as preliminary development evidence, not final performance validation.
- Capstone brief: Grade 12 Semester 1 2026/2027, supplied project PDF.

## 7. Revision history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-11-29 | Initial living report: full architecture, test plan, scientific analysis, observed results, synthetic V1 metrics, targets and pending work; YOLO and Firebase selected. |
| 0.2 | 2026-11-29 | Approved fire/smoke vision scope, single-zone prototype, English public read-only dashboard, readings/graphs/alerts, and Telegram notifications on Warning, Fire and recovery. |
| 0.3 | 2026-11-29 | Added measured baseline statistics and preliminary video evidence, documented input-domain mismatch, generalized YOLO methodology and added integrated-system planning estimates. |
| 0.4 | 2026-11-29 | Added additional temperature/humidity observations and unidentified numerical log; flagged out-of-training-range cold reading and pending reference measurements. |
| 0.5 | 2026-11-29 | Added calibration acceptance points, reference methods and timing budget; verified training metrics from the saved model; prepared PDF report edition. |
