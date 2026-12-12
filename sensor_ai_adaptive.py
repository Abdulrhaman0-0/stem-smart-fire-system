"""Adaptive advisory inference: Sharp is optional, core OOD remains a fault."""
import argparse
import csv
import json
import math
from pathlib import Path
from sensor_ai_adaptive_models import SensorAI as Model, train, AI_FIELDS as BASE_FIELDS

AI_FIELDS = BASE_FIELDS + ["sensor_ai_model", "sharp_ai_status", "sharp_valid_window"]


class SensorAI:
    def __init__(self, model_path):
        path = Path(model_path)
        self.fallback = Model(path)
        self.full = Model(path.with_name(path.stem + "_full" + path.suffix))

    def reset(self):
        self.fallback.reset()
        self.full.reset()

    def predict(self, row):
        base = self.fallback.predict(row)
        status = "missing_or_invalid"
        dust = None
        try:
            dust = float(row["sharp_estimated_ao_peak_v"])
            if math.isfinite(dust):
                low, high = self.full.bundle["ranges"]["dust_voltage_v"]
                status = "in_range_proxy" if low <= dust <= high else "out_of_range"
        except (KeyError, ValueError, TypeError):
            pass
        valid_window = 0
        if base["sensor_ai_state"] == "FAULT":
            self.full.reset()
            result, selected = base, "none"
        elif status == "in_range_proxy":
            full = self.full.predict(row)
            valid_window = full["sensor_ai_samples"]
            if full["sensor_ai_window_ready"] and base["sensor_ai_window_ready"] and full["sensor_ai_state"] != "FAULT":
                result, selected = full, "full"
            else:
                result, selected = base, "fallback" if base["sensor_ai_window_ready"] else "none"
        else:
            self.full.reset()
            result, selected = base, "fallback" if base["sensor_ai_window_ready"] else "none"
        result = dict(result)
        if status == "out_of_range":
            result["sensor_ai_out_of_range"] = ",".join(filter(None, [result["sensor_ai_out_of_range"], "dust_voltage_v"]))
        result.update(sensor_ai_model=selected, sharp_ai_status=status,
                      sharp_valid_window=valid_window,
                      sensor_ai_proxy="estimated_ao_peak_unvalidated" if selected == "full" else "none",
                      sensor_ai_input_validated=False)
        if selected == "full":
            result["sensor_ai_reason"] = "Sharp proxy included; experimental advisory only"
        elif selected == "fallback":
            result["sensor_ai_reason"] = "Sharp excluded or valid window incomplete; experimental advisory only"
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--train", type=Path)
    p.add_argument("--replay", type=Path)
    p.add_argument("--model", type=Path, default=Path("ai/fire_model_adaptive.joblib"))
    a = p.parse_args()
    if a.train:
        train(a.train, a.model, False)
        train(a.train, a.model.with_name(a.model.stem + "_full" + a.model.suffix), True)
    elif a.replay:
        ai = SensorAI(a.model)
        with a.replay.open(newline="") as f:
            prev = None
            for row in csv.DictReader(f):
                if row.get("episode_id") != prev:
                    ai.reset()
                    prev = row.get("episode_id")
                print(json.dumps(ai.predict(row)))
    else:
        p.error("Specify --train or --replay")


if __name__ == "__main__":
    main()
