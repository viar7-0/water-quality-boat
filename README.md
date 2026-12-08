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
6. [Roadmap](#roadmap)
7. [Known Limitations](#known-limitations)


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
