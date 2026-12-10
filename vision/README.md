# SmartFire standalone Camera AI

Independent educational test; no GPIO, sensor AI, relay, pump, or cloud actions. A visual detection is not a confirmed real fire. Do not light a fire for testing.

## Quick start on Raspberry Pi 5 (64-bit OS)

From repository root, use a separate virtual environment to avoid changing the sensor environment:

```bash
python3 -m venv .vision-venv
source .vision-venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r vision/requirements.txt
mkdir -p vision/models
curl -fL https://huggingface.co/rabahdev/fire-smoke-yolov8n/resolve/main/best.pt -o vision/models/fire_yolov8n.pt
python -m vision.camera_fire --show
```

The external pretrained YOLOv8n checkpoint is from https://huggingface.co/rabahdev/fire-smoke-yolov8n (AGPL-3.0); not trained or independently validated by SmartFire. Use only checkpoints from sources you trust: PyTorch .pt files can contain executable pickle data. The model card reports mAP50 0.754, overall recall 0.688 and precision 0.766 on its D-Fire test split; these are not prototype accuracy. Review the model card and AGPL terms before redistribution. This first test requires internet for package and model downloads; inference is local. Do not commit downloaded weights, private snapshots or virtual environments.

Use --show in desktop/VNC; omit it on SSH/headless. If the OpenCV GUI backend is unavailable, omit --show. Use q/Esc in the window or Ctrl+C in the terminal to exit. USB camera default is index 0; use --source 1 if necessary, or --source path/to/test.mp4 for recorded footage.

```bash
python -m vision.camera_fire --show --snapshots /tmp/smartfire-alerts
```

Default confidence threshold 0.50, 2 consecutive processed frames to confirm, 3 consecutive processed frames to clear, inference size 416. These are trial settings, not validated alarm thresholds. Smoke confidence is reported but smoke alone does not emit FIRE_DETECTED. JSONL stdout events READY, STATUS, FIRE_DETECTED, FIRE_CLEARED, CAMERA_OR_AI_FAULT and STOPPED are for future integration. Alert text appears on stderr. The script does not send SMS, WhatsApp, or remote alerts. Faults do not issue an all-clear. A missed detection does not prove a fire is absent.

## Custom training (GPU computer or Colab, not Pi)

Dataset: https://github.com/gaia-solutions-on-demand/DFireDataset . Prepare YOLO train/val/test directories and data.yaml with actual paths and class names (0 smoke, 1 fire for the cited dataset version). Keep independent source videos/scenes together across splits to avoid leakage.

```bash
python -m pip install -r vision/requirements.txt
python -m vision.train_yolo --data /path/to/data.yaml --epochs 50 --device 0
```

Copy the resulting runs/smartfire/dfire/weights/best.pt to vision/models/fire_yolov8n.pt on Pi, or use --model with the actual path. Training has not been executed here. Optional NCNN export for improved Pi performance after baseline testing:
```bash
yolo export model=vision/models/fire_yolov8n.pt format=ncnn imgsz=416
python -m vision.camera_fire --model vision/models/fire_yolov8n_ncnn_model --show
```

Test with recorded fire videos displayed on a screen and normal scenes, orange objects, bright light and reflections. Record actual detection/false alarms and inference_ms. Screen playback is a functional demonstration only, not real-world validation.
