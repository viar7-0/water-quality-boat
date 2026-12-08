#pragma once

#include "../sensors/water_sensors.h"
#include <stddef.h>

struct GpsFix {
    char timestamp[24];  // ISO-8601 UTC string e.g. "2026-12-08T10:15:30Z"
    double lat;
    double lon;
    float heading_deg;   // Course over ground [0, 360)
    float speed_mps;
    bool valid;
};

// Initialize GPS serial UART (real NEO-6M) or simulated path state.
void initGps();

// Feed one NMEA character from NEO-6M UART (when USE_SIMULATED_GPS == 0).
void feedGpsChar(char c);

// Parse a complete NMEA line ($GPRMC or $GPGGA); returns true if fix updated.
bool parseNmeaSentence(const char* sentence, GpsFix* outFix);

// Obtain the latest GPS fix (either from NEO-6M or advancing the simulated path).
GpsFix getGpsFix(unsigned long nowMs);

// Format a CSV log line: time,lat,lon,pH,turbidity,TDS,temp
void formatCsvLogLine(const GpsFix& fix,
                      const WaterReading& reading,
                      char* outBuf,
                      size_t bufSize);

// Format a JSON payload suitable for HTTP POST to the dashboard.
void formatTelemetryJson(const GpsFix& fix,
                         const WaterReading& reading,
                         float targetHeadingDeg,
                         int waypointIdx,
                         char* outBuf,
                         size_t bufSize);
