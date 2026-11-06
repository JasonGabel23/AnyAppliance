#Washer_Data_Collector.py

import csv, time
from datetime import datetime

CURRENT_LABEL = "idle"  # updated by your labeling input (keypress/button/touchscreen)

with open("../DataSets/washer_data.csv", "a", newline="") as f:
    writer = csv.writer(f)
    while True:
        row = [
            datetime.now().isoformat(),

            #need to implement with hardware
            read_vibration_rms(), 
            read_current_rms(),
            read_surface_temp(),
            read_sound_rms(),
            CURRENT_LABEL
        ]
        writer.writerow(row)
        time.sleep(1)  # 1 Hz sample rate — adjust as needed