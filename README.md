# AnyAppliance
### Retrofit Intelligence for Everyday Appliances

![Raspberry Pi](https://img.shields.io/badge/Raspberry%20Pi-5-C51A4A?logo=raspberrypi)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-Random%20Forest-009688)
![Status](https://img.shields.io/badge/Status-Functional%20Prototype-success)
![Penn State](https://img.shields.io/badge/Penn%20State-EE497-002D72)

## Video Demonstration

**[Click here to watch the AnyAppliance demonstration](./Assets/Demo.mp4)**

[![AnyAppliance Prototype](./Assets/Prototype.png)](./Assets/Demo.mp4)

*Click the prototype image above to access the demonstration video.*

---

## Project Overview

AnyAppliance is a non-invasive, AI-powered embedded system designed to transform conventional household appliances into smart, connected devices without replacement, rewiring, or internal modifications.

The system combines multi-sensor data acquisition, edge machine learning, and real-time monitoring to identify appliance operating stages, detect abnormal conditions, and provide operational insights through an integrated touchscreen and browser-based dashboard.

The prototype was developed and tested on washing machines and dryers.

## Motivation

Conventional household appliances often lack intelligent monitoring and remote accessibility. Replacing functional appliances with smart alternatives can be expensive, while existing retrofit solutions such as smart plugs and basic sensors provide limited operational insights.

AnyAppliance bridges this gap by combining multiple sensing technologies with embedded machine learning in a single adaptable platform.

### Target Audience

- Homeowners with conventional appliances
- Renters and budget-conscious consumers
- Busy families and working professionals
- Elderly and accessibility-focused users
- Shared laundry facilities

## Key Features

- Non-invasive appliance monitoring
- Real-time operating-stage classification
- Appliance-specific machine learning models
- Multi-sensor data acquisition
- Rule-based anomaly detection
- Door status monitoring
- Integrated 7-inch touchscreen
- Browser-based remote monitoring
- Local processing on Raspberry Pi
- Custom 3D-printed enclosure

---

## System Architecture

![System Architecture](./Assets/System%20Architecture.png)

AnyAppliance collects mechanical, acoustic, thermal, and environmental measurements through five integrated sensors.

The Raspberry Pi processes the measurements and performs local machine learning inference using the Anytony AI engine. The resulting appliance state, sensor readings, and alerts are presented through the integrated LCD and web dashboard.

### Processing Pipeline

```mermaid
flowchart LR
    A[Sensor Acquisition] --> B[Feature Extraction]
    B --> C[Random Forest Classifier]
    C --> D[Operating State Prediction]
    D --> E[Anomaly Monitoring]
    E --> F[LCD Display]
    E --> G[Web Dashboard]
```

## Hardware Components

| Component | Function |
| --- | --- |
| Raspberry Pi 5 | Embedded processing, ML inference, and web server |
| Raspberry Pi Sense HAT | IMU-based vibration sensing |
| USB Microphone | Acoustic monitoring |
| DS18B20 | Appliance surface temperature |
| BME280 | Ambient temperature, humidity, and pressure |
| Magnetic Reed Switch | Door status detection |
| 7-inch Touchscreen | Local monitoring interface |
| Custom 3D-Printed Enclosure | Hardware integration and protection |
| Power Supply | System power |

## Software and Technologies

| Technology | Application |
| --- | --- |
| Python | Sensor acquisition, processing, and backend |
| Scikit-learn | Random Forest model development |
| NumPy | Numerical processing and feature extraction |
| Pandas | Dataset processing and analysis |
| Joblib | Model serialization and deployment |
| HTML | Web dashboard structure |
| CSS | User interface design |
| JavaScript | Dynamic dashboard updates |
| Raspberry Pi OS | Embedded operating environment |
| Git & GitHub | Version control and collaboration |

---

## Machine Learning — Anytony

Anytony is the embedded intelligence engine responsible for appliance operating-stage recognition.

Appliance-specific Random Forest models were developed using labeled sensor measurements collected during actual appliance operation.

Vibration and acoustic measurements provide important features for distinguishing between different operating stages.

### Machine Learning Methodology

1. Collect sensor measurements during appliance operation.
2. Label measurements according to operating stages.
3. Process sensor data and extract relevant features.
4. Train appliance-specific Random Forest classifiers.
5. Evaluate classification performance.
6. Deploy trained models on the Raspberry Pi.
7. Perform real-time inference and update user interfaces.

## Experimental Results

| Metric | Washing Machine | Dryer |
| --- | ---: | ---: |
| Dataset samples | 4,761 | 768 |
| Reported model accuracy | 98.6% | 94.8% |
| Operating classes | 6 | 2 |
| Model | Random Forest | Random Forest |

> Accuracy figures represent previously reported offline model evaluations, not independently validated live classification accuracy.

### Washing Machine

The washer model was developed to distinguish between six operating stages:

- Idle
- Fill
- Wash
- Rinse
- Spin
- Finished

![Washer Experimental Results](./Assets/Washer%20Graph.png)

The collected vibration and acoustic measurements exhibit distinct patterns across different washing machine operating stages.

Spin operation produces increased vibration and acoustic activity compared with normal washing, providing useful features for operating-stage classification.

### Dryer

The dryer model distinguishes between two primary operating states:

- Idle
- Tumble

![Dryer Experimental Results](./Assets/Dryer%20Graph.png)

Experimental measurements demonstrate clear differences between idle and tumble conditions across recorded dryer runs.

Vibration and acoustic measurements provide effective features for distinguishing active operation from idle periods.

---

## Anomaly Detection

AnyAppliance supplements machine learning-based operating-stage recognition with rule-based anomaly monitoring.

The system is designed to identify conditions such as:

- Unusual vibration during appliance operation
- Door opening during an active cycle
- Abnormal sensor behavior

Detected conditions can be communicated to users through the monitoring interface.

## User Interface

AnyAppliance provides two monitoring interfaces:

### Integrated Touchscreen

The touchscreen provides direct access to appliance status, sensor measurements, operating stages, door status, and anomaly alerts.

### Browser Dashboard

The browser-based interface provides remote access to the monitoring system through the local network.

The dashboard includes:

- **Overview:** Appliance status and operating-stage prediction
- **Sensors:** Real-time sensor measurements
- **Alerts:** Detected abnormal conditions
- **Connection:** Device communication status

---

## Prototype Design

![AnyAppliance Physical Prototype](./Assets/Prototype.png)

The prototype integrates the Raspberry Pi, sensing hardware, and touchscreen into a custom-designed 3D-printed enclosure.

The enclosure incorporates sensor mounting provisions, cable routing, and accessible internal hardware to support a compact, adaptable retrofit design.

## Estimated Commercial Viability

| Metric | Estimated Value |
| --- | ---: |
| Prototype hardware cost | ~$190 |
| Small-batch manufacturing cost (200 units) | ~$150 per unit |
| Proposed retail price | $250 |

These figures are preliminary planning estimates rather than confirmed manufacturing quotations.

A future design using a custom PCB and integrated sensing hardware could further reduce production costs and improve product scalability.

## Engineering Challenges

- Variation in sensor signatures across appliance operating conditions
- Overlapping vibration patterns during washer-stage transitions
- Generalization across different appliance models and operating loads
- Integration of multiple sensors into a compact enclosure
- Reliable real-time communication between hardware, AI, and user interfaces

## Future Work

- Predictive maintenance and advanced fault classification
- Expanded support for additional household appliances
- Custom PCB development
- Reduced power consumption and manufacturing cost
- Mobile notifications
- Historical sensor analytics
- Improved machine learning generalization across appliance models

---

## Team

**Sumit Chugh**  
[GitHub – Schugh26](https://github.com/Schugh26)

**Jason Gabel**  
[GitHub – JasonGabel23](https://github.com/JasonGabel23)

### Academic Information

- **University:** The Pennsylvania State University
- **Department:** Electrical Engineering and Computer Science
- **Course:** EE497 – Embedded System Application Development
- **Semester:** Fall 2026
- **Instructor:** Dr. Xiaozhen Wang

## References

1. [Raspberry Pi – Sense HAT Documentation](https://www.raspberrypi.com/documentation/accessories/sense-hat.html)
2. [Sense HAT Python API Documentation](https://sense-hat.readthedocs.io/en/latest/)
3. [Scikit-learn – Random Forest Classifier](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html)
4. [Bosch Sensortec – BME280 Datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)
5. [Analog Devices – DS18B20 Documentation](https://www.analog.com/en/products/ds18b20.html)

---

<p align="center">
    <strong>AnyAppliance</strong><br>
    Upgrade the intelligence, not the appliance.<br><br>
    Penn State University | EE497 | Fall 2026
</p>
