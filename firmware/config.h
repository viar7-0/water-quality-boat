#pragma once

// ============================================================================
// Autonomous Water Quality Monitoring Boat - Firmware Configuration
// ============================================================================

// Set to 1 to generate simulated sensor readings (pH, turbidity, TDS, temp).
// Set to 0 when real hardware sensors are wired to the ESP32.
#define USE_SIMULATED_SENSORS 1

// Set to 1 to generate simulated GPS coordinates along a survey path.
// Set to 0 when a NEO-6M / M8N GPS module is connected via UART2.
#define USE_SIMULATED_GPS 1

// Set to 1 to enable microSD CSV logging (requires SD card module on VSPI).
#define USE_SD_LOGGER 0

// Set to 1 to send telemetry over Wi-Fi HTTP POST to the dashboard server.
#define USE_WIFI_HTTP 1

// --- Wi-Fi & Dashboard Settings ---
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define DASHBOARD_URL "http://192.168.1.100:8080/api/readings"
#define SAMPLE_INTERVAL_MS 1000UL

// --- Pin Mapping (ESP32 DevKit v1) ---
#define PIN_PH_ANALOG 34
#define PIN_TURBIDITY_ANALOG 35
#define PIN_TDS_ANALOG 32
#define PIN_TEMP_DS18B20 4

#define PIN_GPS_RX 16  // Connect to GPS TX
#define PIN_GPS_TX 17  // Connect to GPS RX
#define GPS_BAUD 9600

#define PIN_SD_CS 5

// Differential motor PWM pins (via L298N / ESCs)
#define PIN_MOTOR_LEFT_PWM 25
#define PIN_MOTOR_RIGHT_PWM 26

// --- Simulated Survey Area Origin (e.g., local lake / pond) ---
#define SIM_ORIGIN_LAT 12.971600
#define SIM_ORIGIN_LON 77.594600
#define SIM_STEP_METERS 2.5

// --- PID Heading Controller Gains ---
#define PID_KP 1.8f
#define PID_KI 0.05f
#define PID_KD 0.35f
#define BASE_THROTTLE 0.6f
