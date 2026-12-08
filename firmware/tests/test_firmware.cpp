#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "../sensors/water_sensors.h"
#include "../navigation/gps_logger.h"
#include "../navigation/pid_controller.h"

int main() {
    initSensors();
    initGps();

    // 1. Verify simulated sensor functions return valid, realistic ranges
    for (int i = 0; i < 50; ++i) {
        WaterReading r = readAllSensors();
        assert(r.ph >= 0.0f && r.ph <= 14.0f);
        assert(r.turbidity >= 0.0f && r.turbidity <= 1000.0f);
        assert(r.tds >= 0.0f && r.tds <= 2000.0f);
        assert(r.temp >= -5.0f && r.temp <= 60.0f);
    }

    // 2. Verify NMEA $GPRMC parsing for NEO-6M GPS module
    GpsFix parsedFix;
    const char* nmea = "$GPRMC,102530.00,A,1258.2960,N,07735.6760,E,3.50,090.0,081226,,,A*6C";
    bool ok = parseNmeaSentence(nmea, &parsedFix);
    assert(ok);
    assert(parsedFix.valid);
    assert(fabs(parsedFix.lat - 12.9716) < 0.001);
    assert(fabs(parsedFix.lon - 77.5946) < 0.001);
    assert(strcmp(parsedFix.timestamp, "2026-12-08T10:25:30Z") == 0);

    // 3. Verify simulated GPS moves along survey path & CSV format matches spec
    GpsFix f1 = getGpsFix(1000);
    GpsFix f2 = getGpsFix(2000);
    assert(f1.valid && f2.valid);
    assert(f2.lon > f1.lon);  // First leg moves East

    WaterReading sample = readAllSensors();
    char csvLine[160];
    formatCsvLogLine(f2, sample, csvLine, sizeof(csvLine));
    printf("Sample CSV: %s\n", csvLine);
    // Expect 7 comma-separated fields (6 commas)
    int commas = 0;
    for (size_t i = 0; csvLine[i] != '\0'; ++i) {
        if (csvLine[i] == ',') commas++;
    }
    assert(commas == 6);

    // 4. Verify PID wrap-around and differential motor mixing
    assert(fabsf(wrapAngleErrorDeg(10.0f, 350.0f) - 20.0f) < 1e-4f);
    assert(fabsf(wrapAngleErrorDeg(350.0f, 10.0f) - (-20.0f)) < 1e-4f);

    PidState pid;
    initPid(&pid, 1.8f, 0.05f, 0.35f);
    float steerRight = updateHeadingPid(&pid, 90.0f, 45.0f, 1.0f);
    assert(steerRight > 0.0f);
    int leftPwm = 0, rightPwm = 0;
    computeDifferentialMotorPwm(0.6f, steerRight, &leftPwm, &rightPwm);
    assert(leftPwm > rightPwm);  // Turning right requires higher left motor thrust

    printf("All ESP32 firmware C++ unit tests passed!\n");
    return 0;
}
