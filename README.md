# AnyAppliance

EE 497 final project: washer and dryer monitoring with Pi sensors, a browser
dashboard, stage classification, and normal-operation anomaly detection.

## Start the Pi dashboard

Connect the Pi and browser device to the same Wi-Fi network. From the project
folder on the Pi, run:

```sh
python3 Hardware/run.py --host 0.0.0.0 --port 8000
```

Open `http://<pi-address>:8000` in the browser. The browser's washer/dryer
selector posts the appliance choice to `/api/appliance`. The Pi then rotates the
recording session, changes the stage labels, and loads that appliance's model
bundle. The browser polls `/api/readings` for current measurements, predicted
stage, model status, and alerts. Stage buttons post manual labels to `/api/label`.

The Pi must be attached to the appliance selected in the browser. Switching the
browser choice switches model/session configuration; it does not move the
sensors. Access from a different Wi-Fi requires a VPN or secure remote service.

## Measurements and models

The model uses vibration RMS, sound RMS, surface temperature, ambient
temperature, humidity, and pressure. Current is excluded because its sensor is
not working. Door state is kept separate from model input and is only displayed
on the dashboard. A door reading stays `unknown` until a GPIO reader for the
actual door sensor is configured.

The Random Forest and XGBoost stage classifiers are evaluated during training;
the higher scoring classifier is saved for Pi inference. An Isolation Forest is
trained per stage from the labeled baseline readings. Three consecutive
outlier readings trigger a browser alert. These alerts identify unusual sensor
patterns, not confirmed appliance faults.

Install the packages in `requirements.txt` and the hardware-specific Pi sensor
libraries. Train the models from the project folder:

```sh
python3 AI/Washer_RForest.py
python3 AI/Dryer_RForest.py
```

Training reads sessions from `DataSets/washer/<session>/readings.csv` and
`DataSets/dryer/<session>/readings.csv`. New model bundles are saved in
`AI/artifacts/`; start or restart `Hardware/run.py` to load them.

Your supplied washer session is included under
`DataSets/washer/washer_20261203_194010_722715/`. The two accidental stage
changes at 00:58 UTC are corrected in its `readings.csv` and `labels.csv`: wash
continues until the actual rinse at 01:01:39 UTC. The trainer also applies this
short-label correction when reading that session. The session is useful for a
prototype, but collect additional complete washer and dryer sessions before
judging accuracy; readings from one cycle do not provide an independent test.

## Hardware notes

The collector reads DS18B20, BME280, Sense HAT accelerometer, and USB microphone
values. It stores 1 Hz sensor summaries plus raw acceleration samples in
separate appliance sessions. Microphone diagnostics are stored under
`DataSets/diagnostics/`. Current and door GPIO readers are hardware-specific and
must be configured for the actual sensor wiring.
