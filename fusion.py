"""Experimental fusion policy. No actuator access; NORMAL is not a safety clearance."""
import json
import math
import time
from pathlib import Path

FIELDS = ["fusion_state", "fusion_reason", "fusion_degraded",
          "vision_age_s", "vision_fire_active", "vision_fire_confidence",
          "vision_smoke_confidence"]


def read_vision(path, now=None):
    now = time.monotonic() if now is None else now
    try:
        v = json.loads(Path(path).read_text())
        age = now - float(v.get("capture_monotonic_s", v["monotonic_s"]))
        if not 0 <= now - float(v["monotonic_s"]) <= 6:
            return None
        fire = float(v["fire_confidence"])
        smoke = float(v["smoke_confidence"])
        if not (0 <= age <= 6 and 0 <= fire <= 1 and 0 <= smoke <= 1):
            return None
        if v["event"] not in ("STATUS", "FIRE_DETECTED", "FIRE_CLEARED"):
            return None
        if not isinstance(v["fire_active"], bool):
            return None
        return dict(age=age, fire=fire, smoke=smoke, active=v["fire_active"])
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


class Fusion:
    def __init__(self):
        self.state = "WARMUP"
        self.clear_count = 0

    def update(self, row, vision):
        sensor = row.get("sensor_ai_state", "FAULT")
        flame = row.get("flame_detected")
        direct = flame == 1
        visual = vision is not None and vision["active"]
        smoke = vision is not None and vision["smoke"] >= .5
        core_fault = sensor == "FAULT" or flame not in (0, 1)
        degraded = (core_fault or vision is None or
                    row.get("sharp_ai_status") != "in_range_proxy" or
                    row.get("sensor_ai_model") != "full")
        if direct:
            desired, reason = "FIRE", "Direct flame sensor alarm (demo)"
        elif visual and sensor == "FIRE":
            desired, reason = "FIRE", "Camera and sensor AI agree (demo)"
        elif visual or smoke or sensor in ("WARNING", "FIRE"):
            desired, reason = "WARNING", "Single-source detection or advisory AI"
        elif core_fault or vision is None:
            desired, reason = "FAULT", "Core sensor or fresh vision unavailable"
        elif sensor == "WARMUP":
            desired, reason = "WARMUP", "Sensor window incomplete"
        else:
            desired, reason = "NORMAL", "No current positive evidence"
        rank = {"WARNING": 1, "FIRE": 2}
        if self.state in rank and rank.get(desired, 0) < rank[self.state]:
            # Never silently clear an alert on lost data.
            if core_fault or vision is None or sensor == "WARMUP":
                self.clear_count = 0
                desired, reason = self.state, "Previous alert retained; data unavailable"
            else:
                self.clear_count += 1
                if self.clear_count < 3:
                    desired, reason = self.state, "Previous alert retained; recovery filter"
                else:
                    self.clear_count = 0
        else:
            self.clear_count = 0
        self.state = desired
        return dict(fusion_state=desired, fusion_reason=reason,
                    fusion_degraded=degraded,
                    vision_age_s=round(vision["age"], 3) if vision else None,
                    vision_fire_active=vision["active"] if vision else None,
                    vision_fire_confidence=vision["fire"] if vision else None,
                    vision_smoke_confidence=vision["smoke"] if vision else None)
