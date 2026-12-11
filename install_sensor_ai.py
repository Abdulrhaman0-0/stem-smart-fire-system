#!/usr/bin/env python3
"""Install the exact original SmartFire v1 inference package from a local ZIP."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
ZIP_SHA = "810af9bfdfcd5be99a05bdfb710a19f4af202831cdc952d41b1e3555c38c342c"
MODEL_SHA = "31da130961c9b4fd7ecb44ce8576080692290cf136acd528e2de661d91f2cb1f"
FILES = ["requirements-ai.txt", "ai/__init__.py", "ai/features.py",
         "ai/predictor.py", "ai/fire_model.joblib", "ai/metrics.json",
         "ai/train_model.py"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path, nargs="?", default=ROOT / "smartfire_ai_v1.zip")
    args = p.parse_args()
    if not args.archive.is_file():
        p.error("Original smartfire_ai_v1.zip missing. Download it or add it to the repo root.")
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != ZIP_SHA:
        p.error("ZIP checksum mismatch. Use the original package.")
    with ZipFile(args.archive) as z:
        contents = {name: z.read("smartfire_ai_v1/" + name) for name in FILES}
    if hashlib.sha256(contents["ai/fire_model.joblib"]).hexdigest() != MODEL_SHA:
        p.error("Model checksum mismatch.")
    for name, data in contents.items():
        dest = ROOT / name
        if dest.exists() and dest.read_bytes() != data:
            p.error(f"Refusing to overwrite modified file: {name}")
    for name, data in contents.items():
        dest = ROOT / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    subprocess.run([sys.executable, "-m", "pip", "install", "-r",
                    str(ROOT / "requirements-ai.txt")], check=True)
    sys.path.insert(0, str(ROOT))
    from sensor_ai import SensorAI
    SensorAI(ROOT / "ai/fire_model.joblib")
    print("Original model installed and loaded successfully.")


if __name__ == "__main__":
    main()
