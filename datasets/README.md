# CSVFit: Industrial Hall sensor-feature experiment

## Ready-to-use CSV files
- `industrial_hall_csvfit_4000.csv` — 4,000 reproducibly sampled rows, good for a quick browser experiment.
- `industrial_hall_csvfit_full.csv` — all 248,502 source rows (heavier for browser-based ML).

**Feature columns:** Temperature_Room, Humidity_Room, PM_Total_Room, VOC_Room_RAW.
**Target (last column):** fire, where 0 = No Fire and 1 = Fire.

The original dataset is by Pascal V (2024), Industrial Hall, Mendeley Data v1, DOI: 10.17632/yghykzm4km.1, CC BY 4.0:
https://data.mendeley.com/datasets/yghykzm4km/1

## Important science/engineering limitations
- Temperature/Humidity align in measurement type with BME280.
- PM_Total_Room is NOT directly a calibrated Sharp GP2Y1014AU0F reading.
- VOC_Room_RAW is NOT directly the MQ-2 voltage.
- IR Flame is NOT included in these four numeric features.
- ADS1115 is an ADC, not a sensor feature.
- No experimental metadata is included in CSVFit files; row-wise random train/test splitting can overestimate model performance because source readings are time-correlated. Use experiment-based validation separately before claiming model accuracy.
- This is **research/preliminary model data only**, NOT a deployable model for the purchased sensors.

## Local generation
Download original ZIP from the Mendeley link above. Then from repository root:
```bash
python3 training/prepare_csvfit.py "/path/to/Indoor Fire Dataset with Distributed Multi-Sensor Nodes (Industrial Hall).zip"
```
This writes both CSV files into `datasets/`.

## CSVFit
Open https://csvfit.com/ and select `industrial_hall_csvfit_4000.csv`.
CSVFit uses **the last column as the label**. As currently documented, CSVFit is a browser-based playground using KNN, **not a Random Forest training/deployment platform**. Do not use CSVFit's row-random accuracy as proof of generalization. For production-like evaluation, train Random Forest via scikit-learn with held-out experiments.
