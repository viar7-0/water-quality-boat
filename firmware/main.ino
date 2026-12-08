#include "config.h"
#include "sensors/water_sensors.h"
#include "navigation/gps_logger.h"
#include "navigation/pid_controller.h"
#include "comms/telemetry.h"

#if USE_SD_LOGGER
#include <SPI.h>
#include <SD.h>
#endif

PidState headingPid;
unsigned long lastSampleMs = 0;

void logCsvToSd(const char* line) {
#if USE_SD_LOGGER
    File f = SD.open("/water_log.csv", FILE_APPEND);
    if (f) {
        f.println(line);
        f.close();
    }
#else
    (void)line;
#endif
}

void setup() {
    Serial.begin(115200);
    delay(500);

    Serial.println("=== Autonomous Water Quality Boat (ESP32) ===");
    initSensors();
    initGps();
    initPid(&headingPid, PID_KP, PID_KI, PID_KD);
    initWifiTelemetry();

    pinMode(PIN_MOTOR_LEFT_PWM, OUTPUT);
    pinMode(PIN_MOTOR_RIGHT_PWM, OUTPUT);

#if USE_SD_LOGGER
    if (SD.begin(PIN_SD_CS)) {
        if (!SD.exists("/water_log.csv")) {
            logCsvToSd("time,lat,lon,pH,turbidity,TDS,temp");
        }
    } else {
        Serial.println("[SD] Card mount failed.");
    }
#endif

    // Print CSV header over serial for easy capture
    Serial.println("time,lat,lon,pH,turbidity,TDS,temp");
}

void loop() {
    unsigned long nowMs = millis();
    if (nowMs - lastSampleMs < SAMPLE_INTERVAL_MS) {
        // Keep feeding GPS UART between samples if hardware GPS is enabled
        getGpsFix(nowMs);
        delay(20);
        return;
    }

    float dtSec = (nowMs - lastSampleMs) / 1000.0f;
    if (dtSec <= 0.0f || dtSec > 5.0f) dtSec = 1.0f;
    lastSampleMs = nowMs;

    // 1. Read sensors (simulated or real hardware inside each function)
    WaterReading reading = readAllSensors();

    // 2. Read GPS & timestamp
    GpsFix fix = getGpsFix(nowMs);

    // 3. Heading PID control (target heading follows path course in demo)
    float targetHeading = fix.heading_deg;
    float steering = updateHeadingPid(&headingPid, targetHeading, fix.heading_deg, dtSec);
    int leftPwm = 0;
    int rightPwm = 0;
    computeDifferentialMotorPwm(BASE_THROTTLE, steering, &leftPwm, &rightPwm);
    analogWrite(PIN_MOTOR_LEFT_PWM, leftPwm);
    analogWrite(PIN_MOTOR_RIGHT_PWM, rightPwm);

    // 4. Format & log CSV line: time,lat,lon,pH,turbidity,TDS,temp
    char csvLine[160];
    formatCsvLogLine(fix, reading, csvLine, sizeof(csvLine));
    Serial.println(csvLine);
    logCsvToSd(csvLine);

    // 5. Send JSON telemetry to web dashboard over Wi-Fi HTTP
    if (ensureWifiConnected()) {
        char jsonPayload[256];
        formatTelemetryJson(fix, reading, targetHeading, 0, jsonPayload, sizeof(jsonPayload));
        int status = sendTelemetryHttp(jsonPayload);
        if (status < 200 || status >= 300) {
            Serial.print("[HTTP] Upload failed, code=");
            Serial.println(status);
        }
    }
}
