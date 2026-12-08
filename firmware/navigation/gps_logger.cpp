#include "gps_logger.h"
#include "../config.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef ARDUINO
#include <Arduino.h>
static HardwareSerial GpsSerial(2);
#endif

namespace {

constexpr double DEG_TO_RAD_D = 3.14159265358979323846 / 180.0;
constexpr double EARTH_RADIUS_M = 6371000.0;

// --- Simulated lawnmower survey waypoints (local meters relative to origin) ---
struct LocalPoint {
    double north_m;
    double east_m;
};

const LocalPoint SIM_WAYPOINTS[] = {
    {0.0, 0.0},
    {0.0, 80.0},
    {20.0, 80.0},
    {20.0, 0.0},
    {40.0, 0.0},
    {40.0, 80.0},
    {60.0, 80.0},
    {60.0, 0.0},
};
const int NUM_SIM_WAYPOINTS = sizeof(SIM_WAYPOINTS) / sizeof(SIM_WAYPOINTS[0]);

double simNorthM = 0.0;
double simEastM = 0.0;
int simTargetWp = 1;
unsigned long lastSimUpdateMs = 0;

// --- NMEA Parser State ---
char nmeaBuf[128];
size_t nmeaIdx = 0;
GpsFix latestRealFix = {"1970-01-01T00:00:00Z", 0.0, 0.0, 0.0f, 0.0f, false};

double nmeaCoordToDecimal(const char* raw, char hemi) {
    if (!raw || raw[0] == '\0') return 0.0;
    double val = atof(raw);
    int degrees = static_cast<int>(val / 100.0);
    double minutes = val - (degrees * 100.0);
    double dec = degrees + (minutes / 60.0);
    if (hemi == 'S' || hemi == 'W') {
        dec = -dec;
    }
    return dec;
}

void formatIsoFromElapsed(unsigned long nowMs, char* out, size_t outSize) {
    // Base UTC epoch offset for deterministic demo timestamps when no RTC/GPS sync
    unsigned long totalSec = nowMs / 1000UL;
    unsigned int sec = totalSec % 60U;
    unsigned int min = (totalSec / 60U) % 60U;
    unsigned int hour = (10U + (totalSec / 3600U)) % 24U;
    snprintf(out, outSize, "2026-12-08T%02u:%02u:%02uZ", hour, min, sec);
}

void offsetMetersToLatLon(double originLat,
                          double originLon,
                          double northM,
                          double eastM,
                          double* outLat,
                          double* outLon) {
    *outLat = originLat + (northM / EARTH_RADIUS_M) * (180.0 / 3.14159265358979323846);
    double cosLat = cos(originLat * DEG_TO_RAD_D);
    if (fabs(cosLat) < 1e-6) cosLat = 1e-6;
    *outLon = originLon + (eastM / (EARTH_RADIUS_M * cosLat)) * (180.0 / 3.14159265358979323846);
}

}  // namespace

void initGps() {
#if !USE_SIMULATED_GPS && defined(ARDUINO)
    GpsSerial.begin(GPS_BAUD, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
#endif
    simNorthM = SIM_WAYPOINTS[0].north_m;
    simEastM = SIM_WAYPOINTS[0].east_m;
    simTargetWp = 1;
    lastSimUpdateMs = 0;
}

bool parseNmeaSentence(const char* sentence, GpsFix* outFix) {
    if (!sentence || !outFix) return false;
    if (strncmp(sentence, "$GPRMC", 6) != 0 && strncmp(sentence, "$GNRMC", 6) != 0) {
        return false;
    }

    // Tokenize comma-separated fields on a local copy.
    char copy[128];
    strncpy(copy, sentence, sizeof(copy) - 1);
    copy[sizeof(copy) - 1] = '\0';

    const char* fields[16] = {nullptr};
    int count = 0;
    char* p = copy;
    fields[count++] = p;
    while (*p && count < 16) {
        if (*p == ',' || *p == '*') {
            *p = '\0';
            fields[count++] = p + 1;
        }
        p++;
    }

    // RMC: 1=time(hhmmss), 2=status(A/V), 3=lat, 4=N/S, 5=lon, 6=E/W, 7=knots, 8=course, 9=date(ddmmyy)
    if (count < 10 || !fields[2] || fields[2][0] != 'A') {
        return false;
    }

    double lat = nmeaCoordToDecimal(fields[3], fields[4][0]);
    double lon = nmeaCoordToDecimal(fields[5], fields[6][0]);
    float speedKnots = fields[7] ? static_cast<float>(atof(fields[7])) : 0.0f;
    float courseDeg = fields[8] ? static_cast<float>(atof(fields[8])) : 0.0f;

    const char* t = fields[1];
    const char* d = fields[9];
    if (strlen(t) >= 6 && strlen(d) >= 6) {
        snprintf(outFix->timestamp,
                 sizeof(outFix->timestamp),
                 "20%c%c-%c%c-%c%cT%c%c:%c%c:%c%cZ",
                 d[4], d[5], d[2], d[3], d[0], d[1],
                 t[0], t[1], t[2], t[3], t[4], t[5]);
    } else {
        snprintf(outFix->timestamp, sizeof(outFix->timestamp), "1970-01-01T00:00:00Z");
    }

    outFix->lat = lat;
    outFix->lon = lon;
    outFix->speed_mps = speedKnots * 0.514444f;
    outFix->heading_deg = courseDeg;
    outFix->valid = true;
    return true;
}

void feedGpsChar(char c) {
    if (c == '\r') return;
    if (c == '\n') {
        nmeaBuf[nmeaIdx] = '\0';
        if (nmeaIdx > 6) {
            parseNmeaSentence(nmeaBuf, &latestRealFix);
        }
        nmeaIdx = 0;
        return;
    }
    if (nmeaIdx < sizeof(nmeaBuf) - 1) {
        nmeaBuf[nmeaIdx++] = c;
    } else {
        nmeaIdx = 0;
    }
}

GpsFix getGpsFix(unsigned long nowMs) {
#if !USE_SIMULATED_GPS
#ifdef ARDUINO
    while (GpsSerial.available() > 0) {
        feedGpsChar(static_cast<char>(GpsSerial.read()));
    }
#endif
    return latestRealFix;
#else
    double dt = (nowMs > lastSimUpdateMs) ? (nowMs - lastSimUpdateMs) / 1000.0 : 1.0;
    if (dt > 5.0) dt = 1.0;
    lastSimUpdateMs = nowMs;

    const LocalPoint& wp = SIM_WAYPOINTS[simTargetWp];
    double dN = wp.north_m - simNorthM;
    double dE = wp.east_m - simEastM;
    double dist = sqrt(dN * dN + dE * dE);

    const double step = SIM_STEP_METERS * dt;
    if (dist <= step) {
        simNorthM = wp.north_m;
        simEastM = wp.east_m;
        simTargetWp = (simTargetWp + 1) % NUM_SIM_WAYPOINTS;
    } else if (dist > 1e-6) {
        simNorthM += (dN / dist) * step;
        simEastM += (dE / dist) * step;
    }

    // Compass heading: 0 = North, 90 = East
    double headingRad = atan2(dE, dN);
    double headingDeg = headingRad * (180.0 / 3.14159265358979323846);
    if (headingDeg < 0.0) headingDeg += 360.0;

    GpsFix fix;
    formatIsoFromElapsed(nowMs, fix.timestamp, sizeof(fix.timestamp));
    offsetMetersToLatLon(SIM_ORIGIN_LAT, SIM_ORIGIN_LON, simNorthM, simEastM, &fix.lat, &fix.lon);
    fix.heading_deg = static_cast<float>(headingDeg);
    fix.speed_mps = static_cast<float>(SIM_STEP_METERS);
    fix.valid = true;
    return fix;
#endif
}

void formatCsvLogLine(const GpsFix& fix,
                      const WaterReading& reading,
                      char* outBuf,
                      size_t bufSize) {
    snprintf(outBuf,
             bufSize,
             "%s,%.6f,%.6f,%.2f,%.2f,%.1f,%.2f",
             fix.timestamp,
             fix.lat,
             fix.lon,
             reading.ph,
             reading.turbidity,
             reading.tds,
             reading.temp);
}

void formatTelemetryJson(const GpsFix& fix,
                         const WaterReading& reading,
                         float targetHeadingDeg,
                         int waypointIdx,
                         char* outBuf,
                         size_t bufSize) {
    snprintf(outBuf,
             bufSize,
             "{\"time\":\"%s\",\"lat\":%.6f,\"lon\":%.6f,"
             "\"ph\":%.2f,\"turbidity\":%.2f,\"tds\":%.1f,\"temp\":%.2f,"
             "\"heading\":%.1f,\"target_heading\":%.1f,\"waypoint_idx\":%d}",
             fix.timestamp,
             fix.lat,
             fix.lon,
             reading.ph,
             reading.turbidity,
             reading.tds,
             reading.temp,
             fix.heading_deg,
             targetHeadingDeg,
             waypointIdx);
}
