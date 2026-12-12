"""Standalone visual fire detector. No GPIO, pump, or cloud access."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

FIRE_NAMES = {"fire", "flame", "flames"}
SMOKE_NAMES = {"smoke"}

STATUS_PATH = None

def emit(event, **fields):
    data = {"source": "camera_yolo",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "monotonic_s": time.monotonic(),
            "event": event, **fields}
    if STATUS_PATH is not None:
        import os
        temp = STATUS_PATH.with_name(STATUS_PATH.name + f".{os.getpid()}.tmp")
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.replace(STATUS_PATH)
    print(json.dumps(data), flush=True)

class FireState:
    def __init__(self, confirm=2, clear=3):
        self.confirm, self.clear = confirm, clear
        self.hits = self.misses = 0
        self.active = False

    def update(self, hit):
        self.hits = self.hits + 1 if hit else 0
        self.misses = 0 if hit else self.misses + 1
        if not self.active and self.hits >= self.confirm:
            self.active = True
            return "FIRE_DETECTED"
        if self.active and self.misses >= self.clear:
            self.active = False
            return "FIRE_CLEARED"
        return None

def main():
    global STATUS_PATH
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default="vision/models/fire_yolov8n.pt")
    p.add_argument("--source", default="0", help="USB camera index or local video path")
    p.add_argument("--imgsz", type=int, default=416)
    p.add_argument("--conf", type=float, default=.5)
    p.add_argument("--confirm-frames", type=int, default=2)
    p.add_argument("--clear-frames", type=int, default=3)
    p.add_argument("--show", action="store_true")
    p.add_argument("--snapshots", type=Path, help="Optional local folder for alert images")
    p.add_argument("--status-file", type=Path, help="Atomic local status for fusion")
    args = p.parse_args()
    STATUS_PATH = args.status_file
    if STATUS_PATH is not None:
        STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
        emit("STARTING", fire_active=False)
    if not 0 < args.conf <= 1 or min(args.confirm_frames, args.clear_frames) < 1:
        p.error("Invalid threshold or frame counts")
    if args.imgsz < 32 or args.imgsz % 32:
        p.error("imgsz must be a positive multiple of 32")
    if not Path(args.model).exists():
        p.error("Model not found. See vision/README.md for model setup.")
    import cv2
    from ultralytics import YOLO
    model = YOLO(args.model, task="detect")
    names = {int(k): str(v).strip().lower() for k, v in
             (model.names.items() if isinstance(model.names, dict) else enumerate(model.names))}
    fire_ids = {k for k, v in names.items() if v in FIRE_NAMES}
    smoke_ids = {k for k, v in names.items() if v in SMOKE_NAMES}
    if not fire_ids:
        raise RuntimeError(f"No fire class in model: {names}")
    camera = args.source.isdecimal()
    source = int(args.source) if camera else args.source
    if not camera and not Path(source).is_file():
        p.error("Source must be a camera index or existing local video")
    cap = cv2.VideoCapture(source, cv2.CAP_V4L2) if camera and sys.platform.startswith("linux") else cv2.VideoCapture(source)
    state = FireState(args.confirm_frames, args.clear_frames)
    try:
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open source: {source}")
        if camera:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        emit("READY", classes=names, threshold=args.conf, confirm_frames=args.confirm_frames)
        failures = 0
        last_report = 0.0
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                if not camera:
                    emit("VIDEO_ENDED", fire_active=state.active)
                    break
                failures += 1
                state.hits = state.misses = 0
                if failures >= 3:
                    raise RuntimeError("Camera read failed 3 times")
                time.sleep(.1)
                continue
            failures = 0
            start = time.monotonic()
            result = model.predict(frame, imgsz=args.imgsz, conf=args.conf, device="cpu", verbose=False)[0]
            fire_conf = smoke_conf = 0.0
            for box in result.boxes:
                cls, conf = int(box.cls.item()), float(box.conf.item())
                if cls in fire_ids:
                    fire_conf = max(fire_conf, conf)
                if cls in smoke_ids:
                    smoke_conf = max(smoke_conf, conf)
            event = state.update(fire_conf >= args.conf)
            data = {"fire_active": state.active, "fire_confidence": round(fire_conf, 4),
                    "smoke_confidence": round(smoke_conf, 4),
                    "inference_ms": round((time.monotonic()-start)*1000, 1)}
            if event:
                emit(event, **data)
                if event == "FIRE_DETECTED":
                    print("WARNING: FIRE DETECTED BY CAMERA (DEMO)", file=sys.stderr, flush=True)
                    if args.snapshots:
                        args.snapshots.mkdir(parents=True, exist_ok=True)
                        name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ.jpg")
                        if not cv2.imwrite(str(args.snapshots / name), result.plot()):
                            print("Snapshot write failed", file=sys.stderr)
            if time.monotonic() - last_report >= 2:
                emit("STATUS", **data)
                last_report = time.monotonic()
            if args.show:
                display = result.plot()
                color = (0, 0, 255) if state.active else (0, 180, 0)
                label = "FIRE DETECTED" if state.active else "NO CONFIRMED FIRE"
                cv2.putText(display, label, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, .7, color, 2)
                cv2.imshow("SmartFire Camera Test", display)
                if cv2.waitKey(1) & 0xff in (ord("q"), 27):
                    break
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        emit("CAMERA_OR_AI_FAULT", error=str(exc), fire_active=state.active)
        raise
    finally:
        cap.release()
        if args.show:
            cv2.destroyAllWindows()
        emit("STOPPED", fire_active=state.active)

if __name__ == "__main__":
    main()
