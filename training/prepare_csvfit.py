#!/usr/bin/env python3
"""Extract CSVFit-friendly features from Mendeley Industrial Hall dataset.

The target column 'fire' MUST be last for csvfit.com.
Columns PM_Total_Room and VOC_Room_RAW are research features, NOT the physical
outputs of Sharp GP2Y1014AU0F and MQ-2 respectively.
"""
import argparse
import csv
import io
import random
import zipfile
from collections import defaultdict
from pathlib import Path

FEATURES = ["Temperature_Room", "Humidity_Room", "PM_Total_Room", "VOC_Room_RAW"]
COLUMNS = FEATURES + ["fire"]

def build(input_zip: Path, output_dir: Path, sample_size: int = 4000, seed: int = 42):
    output_dir.mkdir(parents=True, exist_ok=True)
    full = output_dir / "industrial_hall_csvfit_full.csv"
    sample = output_dir / "industrial_hall_csvfit_4000.csv"
    grouped = defaultdict(list)
    with zipfile.ZipFile(input_zip) as z:
        csv_files = [s for s in z.namelist() if s.lower().endswith(".csv")]
        if not csv_files:
            raise ValueError("No .csv file in input archive")
        with z.open(csv_files[0]) as raw, full.open("w", encoding="utf-8", newline="") as dest:
            rows = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig"))
            missing = set(COLUMNS) - set(rows.fieldnames or [])
            if missing:
                raise ValueError("Missing required columns: " + str(missing))
            writer = csv.writer(dest)
            writer.writerow(COLUMNS)
            for row in rows:
                try:
                    values = [float(row[name]) for name in FEATURES]
                    fire = int(float(row["fire"]))
                    if fire not in (0, 1) or any(not (-float("inf") < v < float("inf")) for v in values):
                        continue
                except (ValueError, TypeError):
                    continue
                result = [str(v) for v in values] + [str(fire)]
                writer.writerow(result)
                grouped[fire].append(result)

    rng = random.Random(seed)
    total = sum(map(len, grouped.values()))
    if total < sample_size:
        raise ValueError("Sample size larger than dataset")
    sample_rows = []
    for label, group in grouped.items():
        count = round(sample_size * len(group) / total)
        sample_rows.extend(rng.sample(group, count))
    rng.shuffle(sample_rows)
    with sample.open("w", encoding="utf-8", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(COLUMNS)
        writer.writerows(sample_rows)
    print(f"Rows: {total}, class counts: " + str({k: len(v) for k, v in grouped.items()}))
    print(f"Wrote {full} and {sample}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zipfile", type=Path, help="Original Mendeley ZIP archive")
    parser.add_argument("--output", type=Path, default=Path("datasets"))
    args = parser.parse_args()
    build(args.zipfile, args.output)
