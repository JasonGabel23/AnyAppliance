# AnyAppliance

EE 497 Raspberry Pi washer monitor with a live browser dashboard, stage
classification, sensor health, and basic anomaly alerts. The dashboard also
offers Dryer and Dishwasher views; live classification and rule alerts are
currently implemented for the washer.

## Run on the Pi

Install the Python dependencies in `requirements.txt` and the Pi-specific
sensor packages. From the project root, start the collector:

```sh
.venv/bin/python Hardware/run.py --host 0.0.0.0 --port 8000
```

Open `http://<pi-address>:8000`. The dashboard includes Overview, Sensors,
Alerts, and Connection pages and a full-screen option. The Pi reads a DS18B20
surface probe, BME280 environmental sensor, Sense HAT accelerometer, USB
microphone, and a GPIO17 reed switch. The reed switch is wired between GPIO17
and ground; use `--invert-door` if its open/closed interpretation is reversed.
Check `/api/readings` for current sensor status and predictions.

## Classification and alerts

The trained washer model is loaded from `AI/artifacts/washer.joblib` when the
collector starts. That local model file is ignored by Git. Training code is in
`AI/`, but running the dashboard does not retrain the model.

The classifier uses vibration RMS and sound RMS. The displayed cycle stage
confirms Spin after ten seconds and holds it through brief slowdowns that may
look like Wash. After Spin, sustained Idle/Finished predictions are required
for 90 seconds before the dashboard displays Finished.

The existing stage-specific anomaly models report unusual sensor patterns
after three consecutive outlier readings. In addition, the washer reports a
door left open during Wash, Rinse, or Spin and vibration above 3 m/s² during
those stages, provided the condition persists for five seconds. Sensor
availability is reported separately. Alerts describe unusual observations;
they do not diagnose a mechanical fault. Do not open the door on a running
washer just to test an alert.

## Recordings

Live recordings are stored under `DataSets/<appliance>/<session>/`. The raw
recordings and model artifacts stay on the Pi and are excluded from Git. Back
them up separately before moving or reinstalling the project. The washer
session `washer_20261204_013123_154493` has uncertain Wash/Rinse labels; check
its original `labels.csv` before using it for training.
