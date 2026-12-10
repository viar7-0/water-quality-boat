# water-quality-boat
# Autonomous Water Quality Monitoring Boat: Software

Software for a small autonomous boat that maps pollution in a lake, pond, river, or canal. The boat follows GPS waypoints over a survey area, records water-quality readings tagged with location and time, and sends them to a dashboard that shows live values and a pollution map.

> **Project status: software prototype complete (simulation, cleaning, dashboard, and simulated ESP32 firmware ready).** Sensor readings are currently **simulated**. Each sensor function (`readPH()`, `readTurbidity()`, `readTDS()`, `readTemp()`) is isolated so real drivers can replace only the function body without changing the rest of the code. See [Project Status](#project-status).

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
| Simulated sensor layer (ESP32) | Done | `readPH()`, `readTurbidity()`, `readTDS()`, `readTemp()` |
| Data logging (time, GPS, readings) | Done | `time,lat,lon,pH,turbidity,TDS,temp` CSV + NEO-6M NMEA parser |
| Waypoint / coverage-path generator | Done | Zigzag pattern over survey area (`simulation/waypoints.py`) |
| PID heading control | Done | Tested in simulation with heading & cross-track error plots |
| Dashboard prototype | Done | Live HTTP receiver, boat map, live charts, alert feed |
| Data cleaning (spikes, smoothing) | Done | Hampel spike removal + moving average + before/after plots |
| Real sensor integration | Planned | Awaiting hardware |
| Obstacle avoidance | Planned | |
| Failsafe return and manual override | Planned | |
| Pollution heatmap (kriging) | Planned | Needs real field data |
| Anomaly detection | Planned | z-score / Isolation Forest |
| Adaptive sampling | Planned | |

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
├── firmware/                # ESP32 code (Arduino / PlatformIO)
│   ├── config.h             # Pins, Wi-Fi, dashboard URL, simulation flags
│   ├── sensors/             # readPH(), readTurbidity(), readTDS(), readTemp()
│   ├── navigation/          # NEO-6M NMEA + simulated GPS, CSV logger, PID
│   ├── comms/               # Wi-Fi HTTP POST telemetry upload
│   ├── tests/               # Desktop C++ unit tests
│   ├── platformio.ini       # PlatformIO build config
│   └── main.ino
├── simulation/              # Python zigzag waypoints & PID boat simulation
│   ├── waypoints.py
│   ├── pid_sim.py
│   ├── plotting.py
│   └── outputs/             # Generated waypoints, trajectory, and plots
├── dashboard/               # HTTP telemetry server + web dashboard
│   ├── server.py
│   ├── demo_sender.py       # Simulates ESP32 HTTP POST stream
│   └── static/              # Map, live KPI cards, time-series chart
├── data/
│   ├── sample_logs/         # Simulated raw and cleaned CSV logs
│   └── processing/          # Hampel spike removal, smoothing, before/after plots
├── tests/                   # End-to-end Python test suite
└── README.md
```

---

## Quick Start

All Python components use the standard library (no `pip install` required; `pycairo` is used automatically when present to also export PNG plots alongside SVG).

```bash
# 1. Generate zigzag survey waypoints, run PID boat simulation, and create sample log
python3 simulation/pid_sim.py

# 2. Run spike removal and smoothing on the simulated log + before/after plots
python3 data/processing/clean_data.py

# 3. Launch the live web dashboard (with built-in demo replay button)
python3 dashboard/server.py
# Open http://localhost:8080 in your browser (or run with --demo to auto-stream)

# Optional: stream readings from a separate terminal like an ESP32 over HTTP
python3 dashboard/demo_sender.py

# 4. Run Python + C++ firmware unit tests
python3 tests/test_all.py
g++ -Wall -Wextra -Werror -std=c++17 firmware/tests/test_firmware.cpp firmware/sensors/water_sensors.cpp firmware/navigation/gps_logger.cpp firmware/navigation/pid_controller.cpp firmware/comms/telemetry.cpp -lm -o /tmp/test_firmware && /tmp/test_firmware
```

---



## Roadmap

- [x] Software architecture and module design
- [x] Simulated sensor layer and data logging
- [x] Waypoint generator and PID simulation
- [x] Dashboard prototype
- [x] Data cleaning pipeline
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
