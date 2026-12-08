#include "telemetry.h"
#include "../config.h"

#ifdef ARDUINO
#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#endif

void initWifiTelemetry() {
#if USE_WIFI_HTTP && defined(ARDUINO)
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    Serial.print("[WiFi] Connecting to ");
    Serial.println(WIFI_SSID);
    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && (millis() - start) < 10000UL) {
        delay(250);
        Serial.print(".");
    }
    if (WiFi.status() == WL_CONNECTED) {
        Serial.print("\n[WiFi] Connected, IP: ");
        Serial.println(WiFi.localIP());
    } else {
        Serial.println("\n[WiFi] Timeout - will retry in background.");
    }
#endif
}

bool ensureWifiConnected() {
#if USE_WIFI_HTTP && defined(ARDUINO)
    if (WiFi.status() == WL_CONNECTED) {
        return true;
    }
    WiFi.reconnect();
    return false;
#else
    return false;
#endif
}

int sendTelemetryHttp(const char* jsonPayload) {
#if USE_WIFI_HTTP && defined(ARDUINO)
    if (!jsonPayload || WiFi.status() != WL_CONNECTED) {
        return -1;
    }
    HTTPClient http;
    http.begin(DASHBOARD_URL);
    http.addHeader("Content-Type", "application/json");
    http.setTimeout(3000);
    int code = http.POST(jsonPayload);
    http.end();
    return code;
#else
    (void)jsonPayload;
    return -1;
#endif
}
