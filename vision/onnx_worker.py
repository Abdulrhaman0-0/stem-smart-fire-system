"""ONNX camera worker for SmartFire fusion; no GPIO or actuator access."""
import argparse
import json
import math
import os
from pathlib import Path
import signal
import time

from vision_test import VisionModel, WEIGHTS


class FireTracker:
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
        return "STATUS"


def publish(path, event, **fields):
    data = dict(source="camera_onnx", event=event,
                monotonic_s=time.monotonic(), **fields)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", default="0")
    p.add_argument("--show", action="store_true")
    p.add_argument("--confidence", type=float, default=.35)
    p.add_argument("--status-file", type=Path, default=Path("data/vision_status.json"))
    p.add_argument("--duration", type=float, default=0, help="0 runs until stopped")
    p.add_argument("--max-fps", type=float, default=3, help="Inference FPS cap; 0 disables cap")
    a = p.parse_args()
    if not math.isfinite(a.max_fps) or a.max_fps < 0:
        p.error("Invalid FPS cap")
    if not (0 < a.confidence < 1 and math.isfinite(a.duration) and a.duration >= 0):
        p.error("Invalid confidence or duration")
    path = a.status_file
    path.parent.mkdir(parents=True, exist_ok=True)
    publish(path, "STARTING")
    cap = None
    failed = False

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        import cv2
        cv2.setNumThreads(1)
        model = VisionModel(WEIGHTS, confidence=a.confidence)
        source = int(a.source) if a.source.isdecimal() else a.source
        cap = cv2.VideoCapture(source)
        if isinstance(source, int):
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not cap.isOpened():
            raise RuntimeError("Camera/video unavailable")
        tracker = FireTracker()
        started = time.monotonic()
        last_report = 0
        count = 0
        while not a.duration or time.monotonic() - started < a.duration:
            cycle = time.monotonic()
            ok, frame = cap.read()
            if not ok or frame is None:
                if isinstance(source, int):
                    raise RuntimeError("Camera read failed")
                break
            captured = time.monotonic()
            r = model.predict(frame)
            count += 1
            event = tracker.update(r["fire_confidence"] >= a.confidence)
            now = time.monotonic()
            fields = dict(fire_active=tracker.active,
                          fire_confidence=r["fire_confidence"],
                          smoke_confidence=r["smoke_confidence"],
                          inference_ms=r["inference_ms"],
                          fps=round(count / max(.001, now-started), 2),
                          frame=count, capture_monotonic_s=captured)
            # Publish latest completed inference every frame; no stale positive/negative
            # heartbeat if capture or inference stalls.
            publish(path, event, **fields)
            if event != "STATUS" or now - last_report >= 1:
                print(json.dumps(dict(event=event, **fields)), flush=True)
                last_report = now
            if a.show:
                for d in r["detections"]:
                    x, y, x2, y2 = d["xyxy"]
                    color = (0,0,255) if d["class"] == "fire" else (0,180,255)
                    cv2.rectangle(frame,(x,y),(x2,y2),color,2)
                    cv2.putText(frame,f"{d['class']} {d['confidence']:.2f}",
                                (x,max(15,y-5)),cv2.FONT_HERSHEY_SIMPLEX,.5,color,1)
                cv2.imshow("SmartFire ONNX Fusion - Q to quit",frame)
                if cv2.waitKey(1)&255 in (ord("q"),27):
                    break
            if a.max_fps:
                time.sleep(max(0, 1/a.max_fps - (time.monotonic()-cycle)))
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        failed = True
        publish(path,"CAMERA_OR_AI_FAULT",error=str(exc))
        raise
    finally:
        if cap is not None:
            cap.release()
        if not failed:
            publish(path,"STOPPED")
        if a.show and cap is not None:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
