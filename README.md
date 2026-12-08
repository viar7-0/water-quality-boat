# water-quality-boat
# Autonomous Water Quality Monitoring Boat: Software

Software for a small autonomous boat that maps pollution in a lake, pond, river, or canal. The boat follows GPS waypoints over a survey area, records water-quality readings tagged with location and time, and sends them to a dashboard that shows live values and a pollution map.

> **Project status: early stage (about 30% complete).** Sensor readings are currently **simulated**. The sensor functions are written so real drivers can replace them without changing the rest of the code. See [Project Status](#project-status).

---

## Table of Contents

1. [Overview](#overview)
2. [System Architecture](#system-architecture)
3. [Project Status](#project-status)
4. [Hardware](#hardware)
5. [Repository Structure](#repository-structure)
6. [Getting Started](#getting-started)
7. [Data Format](#data-format)
8. [Roadmap](#roadmap)
9. [Known Limitations](#known-limitations)


---

## Overview

Manual water sampling is slow, labor-intensive, and covers only a few spots. This project uses an autonomous boat to give continuous, GPS-tagged readings across a whole water body, which helps find algal blooms and sewage inflow.

**How it works**

1. **Mark the area:** draw the survey zone on a map.
2. **Plan the route:** the software generates waypoints in a coverage pattern.
3. **Record data:** the ESP32 logs sensor readings with GPS and time at each point.
4. **View the map:** the dashboard shows live position, sensor values, and a pollution map.

---

## System Architecture

```
 +-------------------+        +-------------------+        +-------------------+
 |  Sensors          |        |  ESP32            |        |  Dashboard        |
 |  pH, turbidity,   | -----> |  - sensor logging | -----> |  - live position  |
 |  TDS, temperature |        |  - navigation     |  Wi-Fi |  - sensor values  |
 |  GPS, compass     |        |  - PID control    |  (HTTP |  - pollution map  |
 +-------------------+        |  - safety logic   |  /MQTT)|  - alerts         |
                              +-------------------+        +-------------------+
                                       |
                                       v
                              Motor drivers -> 2 DC motors
```

Main software modules:

| Module | Purpose |
| --- | --- |
| Sensor logging | Read and calibrate sensors; save each reading with GPS and time |
| Navigation | Follow GPS waypoints in a coverage pattern over the survey area |
| Heading control | PID controller converts heading error into left/right motor speeds |
| Obstacle avoidance | Detect objects with an ultrasonic sensor; stop and turn away |
| Safety and communication | Failsafe return, manual override, live link to shore |
| Data processing | Remove spikes, fill gaps, smooth noise, align readings with GPS |
| Dashboard | Display live data and the pollution map |

---

## Project Status

| Component | Status | Notes |
| --- | --- | --- |
| Software architecture | Done | See diagram above |
| Simulated sensor layer (ESP32) | Done | pH, turbidity, TDS, temperature |
| Data logging (time, GPS, readings) | Done | CSV format |
| Waypoint / coverage-path generator | In progress | Zigzag pattern over a survey area |
| PID heading control | In progress | Tested in simulation first |
| Dashboard prototype | In progress | Map, live values, chart |
| Data cleaning (spikes, smoothing) | In progress | Tested on simulated logs |
| Real sensor integration | Planned | Awaiting hardware |
| Obstacle avoidance | Planned | |
| Failsafe return and manual override | Planned | |
| Pollution heatmap (kriging) | Planned | Needs real field data |
| Anomaly detection | Planned | z-score / Isolation Forest |
| Adaptive sampling | Planned | |

*Update the statuses above to match your actual progress before the review.*

---

## Hardware

**Controller:** ESP32

**Planned components**

- Sensors: pH, turbidity, TDS / conductivity, waterproof temperature (DS18B20), dissolved oxygen (optional)
- Navigation: GPS module (NEO-6M or M8N), IMU / compass (MPU6050, HMC5883L, or BNO055), ultrasonic sensor
- Propulsion: 2 DC motors with propellers, 2 ESCs / motor drivers
- Power: Li-ion or LiPo pack with BMS, buck converter (5 V / 3.3 V)
- Logging and comms: microSD module, Wi-Fi (ESP32), optional LoRa or 4G
- Manual override: remote controller

> Hardware is not yet connected. The firmware currently runs with simulated sensor values.

---

## Repository Structure

*Adjust this to match your actual folders.*

```
.
├── firmware/            # ESP32 code (Arduino / PlatformIO)
│   ├── sensors/         # Sensor functions (simulated now, real later)
│   ├── navigation/      # GPS, waypoints, PID heading control
│   ├── comms/           # Wi-Fi / MQTT / HTTP data upload
│   └── main.ino
├── simulation/          # Python simulation of waypoint following and PID
├── dashboard/           # Web dashboard (map, live values, charts)
├── data/
│   ├── sample_logs/     # Simulated or recorded CSV logs
│   └── processing/      # Cleaning and analysis scripts
├── docs/                # Diagrams, project slides, notes
└── README.md
```

---

## Getting Started

### 1. Firmware (ESP32)

**Requirements:** Arduino IDE or PlatformIO, ESP32 board support.

```bash
git clone <your-repo-url>
cd <your-repo-folder>/firmware
```

1. Open `main.ino` in the Arduino IDE or PlatformIO.
2. Set your Wi-Fi name, password, and dashboard address in the config section.
3. Select your ESP32 board and port, then upload.
4. Open the Serial Monitor (115200 baud) to see the logged readings.

### 2. Simulation (Python)

```bash
cd simulation
pip install -r requirements.txt
python simulate_boat.py
```

This generates the survey waypoints and plots the simulated boat following them with the PID heading controller.

### 3. Dashboard

```bash
cd dashboard
# add your run instructions here, for example:
# npm install && npm start
```

### 4. Data processing

```bash
cd data/processing
python clean_data.py ../sample_logs/sample.csv
```

---

## Data Format

Each reading is logged as one CSV row:

| Column | Description | Unit |
| --- | --- | --- |
| `timestamp` | Time of reading | ISO 8601 |
| `lat` | Latitude | degrees |
| `lon` | Longitude | degrees |
| `ph` | Acidity | pH |
| `turbidity` | Water clarity | NTU |
| `tds` | Dissolved solids | ppm |
| `temp` | Water temperature | °C |

Example:

```
timestamp,lat,lon,ph,turbidity,tds,temp
2026-12-08T10:15:00,12.7500,80.2000,7.21,14.8,310,27.1
```

---

## Roadmap

- [x] Software architecture and module design
- [x] Simulated sensor layer and data logging
- [ ] Waypoint generator and PID simulation
- [ ] Dashboard prototype
- [ ] Data cleaning pipeline
- [ ] Real sensor drivers and calibration
- [ ] Obstacle avoidance and failsafe logic
- [ ] Kriging heatmap and anomaly detection
- [ ] Adaptive sampling
- [ ] Field test on a local lake or canal

---

## Known Limitations

- Sensor data is simulated until the hardware is integrated.
- Sensors must be calibrated against reference solutions before any field test, and readings can drift over time.
- GPS accuracy may drop near trees or buildings.
- Holding course in wind and current has not yet been tested on the water.

---
