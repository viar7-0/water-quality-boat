#pragma once

// Connect ESP32 to Wi-Fi (non-blocking retry friendly).
void initWifiTelemetry();

// Ensure Wi-Fi stays connected. Returns true if connected.
bool ensureWifiConnected();

// POST a JSON telemetry string to DASHBOARD_URL.
// Returns HTTP status code (e.g. 200/201), or negative on failure.
int sendTelemetryHttp(const char* jsonPayload);
