#AnyAppliance_Client.py


import tkinter as tk
from tkinter import *
import random
import time
import socket
import json


# Set up server details
IP_ADDR = '127.0.0.1'
PORT = 9606  # Must match the port number used in server.py


class Root(Tk):
    def __init__(self):
        super(Root, self).__init__()
        self.title("AnyAppliance Dashboard")
        self.geometry("800x600")
        self.connected = False

        self.grid_columnconfigure(0, weight=1)

        #Create a frame for each section
        self.id_frame = Frame(self,bd=2, relief="solid")
        self.name_frame = Frame(self,bd=2, relief="solid")
        self.time_frame = Frame(self,bd=2, relief="solid")
        self.seq_frame = Frame(self,bd=2, relief="solid")
        self.readings_frame = Frame(self,bd=2, relief="solid")
        self.sur_temp_frame = Frame(self.readings_frame)
        self.amb_temp_frame = Frame(self.readings_frame)
        self.hum_frame = Frame(self.readings_frame)
        self.vib_frame = Frame(self.readings_frame)
        self.sound_frame = Frame(self.readings_frame)
        self.door_state_frame = Frame(self.readings_frame)
        self.sensor_frame = Frame(self,bd=2, relief="solid")
        self.temp_probe_frame = Frame(self.sensor_frame)
        self.env_frame = Frame(self.sensor_frame)
        self.imu_frame = Frame(self.sensor_frame)
        self.mic_frame = Frame(self.sensor_frame)
        self.door_frame = Frame(self.sensor_frame)
        self.activity_frame = Frame(self,bd=2, relief="solid")
        self.alerts_frame = Frame(self,bd=2, relief="solid")
        self.button_frame = Frame(self)

        #Insert Frames
        self.id_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.name_frame.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        self.time_frame.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)
        self.seq_frame.grid(row=3, column=0, sticky="nsew", padx=5, pady=5)
        self.readings_frame.grid(row=4, column=0, sticky="nsew", padx=5, pady=5)
        self.read_label = Label(self.readings_frame, text="Readings", font=("Arial", 12, "bold", "underline"))
        self.read_label.pack(fill="x")
        self.sur_temp_frame.pack(fill="x")
        self.amb_temp_frame.pack(fill="x")
        self.hum_frame.pack(fill="x")
        self.vib_frame.pack(fill="x")
        self.sound_frame.pack(fill="x")
        self.door_state_frame.pack(fill="x")
        self.sensor_frame.grid(row=5, column=0, sticky="nsew", padx=5, pady=5)
        self.sensor_label = Label(self.sensor_frame, text="Sensor Status", font=("Arial", 12, "bold", "underline"))
        self.sensor_label.pack(fill="x")
        self.temp_probe_frame.pack(fill="x")
        self.env_frame.pack(fill="x")
        self.imu_frame.pack(fill="x")
        self.mic_frame.pack(fill="x")
        self.door_frame.pack(fill="x")
        self.activity_frame.grid(row=6, column=0, sticky="nsew", padx=5, pady=5)
        self.alerts_frame.grid(row=7, column=0, sticky="nsew", padx=5, pady=5)
        self.button_frame.grid(row=8, column=0, sticky="nsew", padx=5, pady=5)

        #Create & Insert Widgets
        self.id_label = Label(self.id_frame, text="Device ID: ", font=("Arial", 12))
        self.id_label.pack(anchor="w", side="left")
        self.name_label = Label(self.name_frame, text="Appliance Name: ", font=("Arial", 12))
        self.name_label.pack(anchor="w", side="left")
        self.time_label = Label(self.time_frame, text="Timestamp: ", font=("Arial", 12))
        self.time_label.pack(anchor="w", side="left")
        self.seq_label = Label(self.seq_frame, text="Sequence: ", font=("Arial", 12))
        self.seq_label.pack(anchor="w", side="left")
        self.surf_label = Label(self.sur_temp_frame, text="Surface Temperature: ", font=("Arial", 12))
        self.surf_label.pack(anchor="w", side="left")
        self.amb_label = Label(self.amb_temp_frame, text="Ambient Temerature: ", font=("Arial", 12))
        self.amb_label.pack(anchor="w", side="left")
        self.humid_label = Label(self.hum_frame, text="Humidity: ", font=("Arial", 12))
        self.humid_label.pack(anchor="w", side="left")
        self.vib_label = Label(self.vib_frame, text="Vibration: ", font=("Arial", 12))
        self.vib_label.pack(anchor="w", side="left")
        self.sound_label = Label(self.sound_frame, text="Sound: ", font=("Arial", 12))
        self.sound_label.pack(anchor="w", side="left")
        self.door_state_label = Label(self.door_state_frame, text="Door State: ", font=("Arial", 12))
        self.door_state_label.pack(anchor="w", side="left")
        self.temp_probe_label = Label(self.temp_probe_frame, text="Temperature Probe: ", font=("Arial", 12))
        self.temp_probe_label.pack(anchor="w", side="left")
        self.env_label = Label(self.env_frame, text="Enviornment: ", font=("Arial", 12))
        self.env_label.pack(anchor="w", side="left")
        self.imu_label = Label(self.imu_frame, text="IMU: ", font=("Arial", 12))
        self.imu_label.pack(anchor="w", side="left")
        self.mic_label = Label(self.mic_frame, text="Microphone: ", font=("Arial", 12))
        self.mic_label.pack(anchor="w", side="left")
        self.door_label = Label(self.door_frame, text="Door: ", font=("Arial", 12))
        self.door_label.pack(anchor="w", side="left")
        self.activity_label = Label(self.activity_frame, text="Activity State: ", font=("Arial", 12))
        self.activity_label.pack(anchor="w", side="left")
        self.alerts_label = Label(self.alerts_frame, text="Alerts: ", font=("Arial", 12))
        self.alerts_label.pack(anchor="w", side="left")

        #Buttons 
        self.start_button = Button(self.button_frame, text="Start Connection", command=self.connection)
        self.start_button.pack(side="left", padx=5)
        self.end_button = Button(self.button_frame, text="End Connection", command=self.end_connection, state=tk.DISABLED)
        self.end_button.pack(side="left", padx=5)

    def connection(self):

        self.connected = True

        # Create and connect the socket
        self.s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.s.connect((IP_ADDR, PORT))
        self.s.settimeout(0.1)

        self.start_button.config(state=tk.DISABLED)
        self.end_button.config(state=tk.NORMAL)

        #Send monitor signal
        monitor_sig = {"type":"monitoring"}
        self.s.sendall(json.dumps(monitor_sig).encode('utf-8'))

        #Call update
        self.update_data()

    def update_data(self):
        if (self.connected == True):
            
            #Retreive data from server
            try:
                data = self.s.recv(1024)
                if not data:
                    print("Server closed connection")
                    self.end_connection()
                    return
                msg = json.loads(data.decode('utf-8'))
                msg_type = msg.get("type")
                payload = msg.get("payload")

            except socket.timeout:
                self.after(100,self.update_data)
                return


            #Update Widgets
            self.id_label.config(text=f"Device ID: {payload['device_id']}", font=("Arial", 12))
            self.name_label.config(text=f"Appliance Name: {payload['appliance_type']}", font=("Arial", 12))
            self.time_label.config(text=f"Timestamp: {payload['timestamp']}", font=("Arial", 12))
            self.seq_label.config(text=f"Sequence: {payload['sequence']}", font=("Arial", 12))
            self.surf_label.config(text=f"Surface Temperature: {round(payload['readings']['surface_temperature_c'],2)}\u00B0C", font=("Arial", 12))
            self.amb_label.config(text=f"Ambient Temerature: {round(payload['readings']['ambient_temperature_c'],2)}\u00B0C", font=("Arial", 12))
            self.humid_label.config( text=f"Humidity: {round(payload['readings']['humidity_pct'],2)}%", font=("Arial", 12))
            self.vib_label.config(text=f"Vibration (rms): {round(payload['readings']['vibration_rms_m_s2'],2)} m/s\u00b2", font=("Arial", 12))
            self.sound_label.config(text=f"Sound: {round(payload['readings']['sound_rms'],3)} dB", font=("Arial", 12))
            self.door_state_label.config(text=f"Door State: {payload['readings']['door_state']}", font=("Arial", 12))
            self.temp_probe_label.config(text=f"Temperature Probe: {payload['sensor_status']['temperature_probe']}", font=("Arial", 12))
            self.env_label.config(text=f"Enviornment: {payload['sensor_status']['enviornment']}", font=("Arial", 12))
            self.imu_label.config(text=f"IMU: {payload['sensor_status']['imu']}", font=("Arial", 12))
            self.mic_label.config(text=f"Microphone: {payload['sensor_status']['microphone']}", font=("Arial", 12))
            self.door_label.config(text=f"Door: {payload['sensor_status']['door']}", font=("Arial", 12))
            self.activity_label.config(text=f"Activity State: {payload['activity_state']}", font=("Arial", 12))
            self.alerts_label.config(text=f"Alerts: {payload['alerts']}", font=("Arial", 12))

            #Send monitor signal
            monitor_sig = {"type":"monitoring"}
            self.s.sendall(json.dumps(monitor_sig).encode('utf-8'))
   
            #Call update again after 3 seconds
            root.after(3000,self.update_data)

    def end_connection(self):

        #End connection
        self.s.close()

        #Update Statuses
        self.connected = False
        self.end_button.config(state=tk.DISABLED)
        self.start_button.config(state=tk.NORMAL)

        #Reset Widgets
        self.id_label.config(text="Device ID: ", font=("Arial", 12))
        self.name_label.config(text="Appliance Name: ", font=("Arial", 12))
        self.time_label.config(text="Timestamp: ", font=("Arial", 12))
        self.seq_label.config(text="Sequence: ", font=("Arial", 12))
        self.surf_label.config(text="Surface Temperature: ", font=("Arial", 12))
        self.amb_label.config(text="Ambient Temerature: ", font=("Arial", 12))
        self.humid_label.config( text="Humidity: ", font=("Arial", 12))
        self.vib_label.config(text="Vibration (rms): ", font=("Arial", 12))
        self.sound_label.config(text="Sound:", font=("Arial", 12))
        self.door_state_label.config(text="Door State: ", font=("Arial", 12))
        self.temp_probe_label.config(text="Temperature Probe: ", font=("Arial", 12))
        self.env_label.config(text="Enviornment: ", font=("Arial", 12))
        self.imu_label.config(text="IMU: ", font=("Arial", 12))
        self.mic_label.config(text="Microphone: ", font=("Arial", 12))
        self.door_label.config(text="Door: ", font=("Arial", 12))
        self.activity_label.config(text="Activity State: ", font=("Arial", 12))
        self.alerts_label.config(text="Alerts: ", font=("Arial", 12))  
    
    

if __name__ == "__main__":
    root = Root()
    root.mainloop()
