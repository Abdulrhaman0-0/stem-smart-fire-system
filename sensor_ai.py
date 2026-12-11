"""Experimental sensor-AI adapter for the original SmartFire v1 model.
Never interprets asynchronous Sharp voltage as a validated dust measurement.
"""
import hashlib
import json
from pathlib import Path

MODEL_SHA256 = "31da130961c9b4fd7ecb44ce8576080692290cf136acd528e2de661d91f2cb1f"
AI_FIELDS = ["sensor_ai_state", "sensor_ai_candidate", "sensor_ai_score",
             "sensor_ai_window_ready", "sensor_ai_samples",
             "sensor_ai_out_of_range", "sensor_ai_reason",
             "sensor_ai_input_validated", "sensor_ai_proxy"]


class SensorAI:
    def __init__(self, model_path, dust_proxy=False):
        path = Path(model_path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA256:
            raise ValueError("Unexpected model artifact; use original trusted v1 model.")
        from ai.predictor import Predictor
        self.predictor = Predictor(path)
        self.dust_proxy = dust_proxy

    def predict(self, row):
        result = dict(sensor_ai_state="FAULT", sensor_ai_candidate="",
                      sensor_ai_score=None, sensor_ai_window_ready=False,
                      sensor_ai_samples=0, sensor_ai_out_of_range="",
                      sensor_ai_reason="", sensor_ai_input_validated=False,
                      sensor_ai_proxy="estimated_ao_peak" if self.dust_proxy else "none")
        if not self.dust_proxy:
            self.predictor.reset()
            result["sensor_ai_reason"] = "Sharp acquisition not equivalent to training; proxy disabled"
            return result
        try:
            r = self.predictor.predict(
                row["temperature_c"], row["humidity_pct"],
                row["mq2_estimated_ao_v"], row["sharp_estimated_ao_peak_v"],
                row["flame_detected"], timestamp=row["elapsed_s"])
            result.update(sensor_ai_state=r["state"],
                          sensor_ai_candidate=r.get("candidate_state", ""),
                          sensor_ai_score=r.get("fire_risk_score"),
                          sensor_ai_window_ready=r.get("model_ready", False),
                          sensor_ai_samples=r.get("samples", 0),
                          sensor_ai_out_of_range=",".join(r.get("out_of_training_range", [])),
                          sensor_ai_reason=r.get("reason", "Unvalidated Sharp peak proxy; advisory only"))
        except Exception as exc:
            self.predictor.reset()
            result["sensor_ai_reason"] = str(exc)
        return result


def main():
    import argparse
    import csv
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--model", type=Path, default=Path("ai/fire_model.joblib"))
    p.add_argument("--experimental-dust-proxy", action="store_true")
    args = p.parse_args()
    adapter = SensorAI(args.model, args.experimental_dust_proxy)
    with args.csv.open(newline="", encoding="utf-8") as f:
        previous = None
        for row in csv.DictReader(f):
            if row.get("episode_id") != previous:
                adapter.predictor.reset()
                previous = row.get("episode_id")
            print(json.dumps({"sample": row.get("sample_index"), **adapter.predict(row)}))


if __name__ == "__main__":
    main()
