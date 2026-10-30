#AnyAppliance_Server.py

import socket
import random
import time
import json

# Set up server details
host = '127.0.0.1'
port = 9606         # Port number for the server

# Create and bind the socket
s = socket.socket()
s.bind((host, port))
# Listen for up to 10 connections
s.listen(10)  

while True:
    try:
        # Accept a connection from a client
        conn, addr = s.accept()
        if conn:
            print(f"Connection established from: {addr}")
            while True:

                msg = {
                    "device_id": "anyappliance_01",
                    "appliance_name": "Washing Machine",
                    "timestamp": "2026-10-27T10:30:00",
                    "sequence": 125,
                    "readings":{
                        "surface_temperature_c": random.uniform(27.0,32.0),
                        "ambient_temperature_c": random.uniform(22.0,24.5),
                        "humidity_pct": random.uniform(45.0,49.0),
                        "vibration_rms_m_s2": random.uniform(0.30,0.40),
                        "sound_rms": random.uniform(0.015,0.020),
                        "door_state": "closed"
                    },
                    "sensor_status":{
                        "temperature_probe": True,
                        "enviornment": True,
                        "imu": True,
                        "microphone": True,
                        "door": True,
                    },
                    "activity_state": "vibration_detected",
                    "alerts": "none"
                }

                #Send Reading Results to Client
                print(f"Message sent.\nSurface Temperature: {msg["readings"]["surface_temperature_c"]}")
                conn.sendall(json.dumps(msg).encode("ascii"))

                # Wait for 3 seconds before sending the next reading
                time.sleep(3)
        else:
            time.sleep(3)
    except:
        # Close the connection if an error occurs
        conn.close()
