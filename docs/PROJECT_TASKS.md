# Software Completion Task Board

Project: STEM Smart Fire System  
Branch: feature/software-completion  
Baseline: Stable Prototype V1 (2026-12-12)

## Accepted baseline — do not change

- Raspberry Pi 5 local processing.
- ONNX YOLOv8n, 320x320 input, 3 FPS cap, 0.35 confidence threshold.
- Adaptive sensor AI with five-sample warmup.
- DHT22 kernel backend.
- Existing fusion policy, LEDs and active-HIGH buzzer.
- Existing GPIO assignments and working sensor wiring.

## Remaining work

| ID | Task | Status | Acceptance criteria |
|---|---|---|---|
| SW-01 | Pump/relay software integration | Active-HIGH polarity confirmed; Pi hardware validation pending | Relay is OFF by default; only fused FIRE requests ON; explicit polarity required; OFF on shutdown; unit tests pass; then supervised hardware test. |
| SW-02 | Firebase Realtime Database | Code implemented; project credentials and Pi validation pending | Secure service-account setup outside Git; latest status, telemetry history and state-change events; durable local outbox; no cloud dependency in local decisions. |
| SW-03 | Web dashboard | Static dashboard implemented; Firebase config/deployment pending | English responsive dashboard; live sensor values, system state, charts and alert history; Firebase client uses restricted database rules. |
| SW-04 | Telegram notifications | Code implemented; bot credentials and Pi validation pending | Bot sends state-change alerts for WARNING/FIRE and recovery to NORMAL; deduplication and persistent retry queue; secrets stored locally. |
| SW-05 | Reliability and startup | Planned | Single launcher/service, graceful shutdown, offline operation, cloud retry and recovery after reboot/network loss. |
| SW-06 | End-to-end verification | Planned | Normal, warning, fire-demo, sensor fault, camera loss, internet loss/recovery, pump OFF on shutdown; record evidence and limitations. |

## Safety and integration rules

1. Fusion and actuator decisions remain local on the Raspberry Pi.
2. Internet/Firebase/Telegram failures must never stop sensor acquisition or local indicators.
3. Pump relay is a supervised demonstration output, not a real fire-suppression safety controller.
4. Pump stays OFF for NORMAL, WARNING, FAULT and WARMUP. It may turn ON only for fused FIRE.
5. Relay input is confirmed active-HIGH by the team (about 3.0–3.3V ON, 0V OFF); verify boot/shutdown behavior on the Pi before pump operation.
6. Do not commit service-account JSON, bot tokens, database secrets, .env, local CSVs or runtime status files.
7. Preserve the accepted AI parameters and existing working GPIO wiring.
