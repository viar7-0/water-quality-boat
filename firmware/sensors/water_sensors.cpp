#include "water_sensors.h"
#include "../config.h"

#include <math.h>
#include <stdlib.h>

#ifdef ARDUINO
#include <Arduino.h>
#else
#include <time.h>
#endif

namespace {

// Uniform random float in [0.0, 1.0].
float randUnit() {
#ifdef ARDUINO
    return static_cast<float>(random(0, 10001)) / 10000.0f;
#else
    return static_cast<float>(rand()) / static_cast<float>(RAND_MAX);
#endif
}

// Approximate zero-mean noise in [-amplitude, +amplitude] using sum of 2 uniforms
// (triangular distribution, softer tails than plain uniform).
float sampleNoise(float amplitude) {
    return ((randUnit() + randUnit()) - 1.0f) * amplitude;
}

// Returns true with probability `prob` (e.g., 0.05 = 5% chance of a spike).
bool shouldSpike(float prob) {
    return randUnit() < prob;
}

float clampf(float val, float lo, float hi) {
    if (val < lo) return lo;
    if (val > hi) return hi;
    return val;
}

// Slow sinusoidal drift so simulated water quality varies naturally across the lake.
unsigned long sampleCounter = 0;

}  // namespace

void initSensors() {
#ifdef ARDUINO
    randomSeed(analogRead(0) ^ micros());
#if !USE_SIMULATED_SENSORS
    pinMode(PIN_PH_ANALOG, INPUT);
    pinMode(PIN_TURBIDITY_ANALOG, INPUT);
    pinMode(PIN_TDS_ANALOG, INPUT);
    // Initialize OneWire / DallasTemperature for PIN_TEMP_DS18B20 here.
#endif
#else
    srand(static_cast<unsigned int>(time(nullptr)));
#endif
}

float readPH() {
#if USE_SIMULATED_SENSORS
    sampleCounter++;
    const float basePH = 7.25f + 0.15f * sinf(sampleCounter * 0.08f);
    float value = basePH + sampleNoise(0.08f);
    if (shouldSpike(0.05f)) {
        // Occasional sensor glitch or localized discharge spike
        value += (randUnit() > 0.5f ? 1.8f : -1.6f);
    }
    return clampf(value, 0.0f, 14.0f);
#else
    // Real pH sensor (analog voltage -> calibrated pH)
    // int raw = analogRead(PIN_PH_ANALOG);
    // float voltage = raw * (3.3f / 4095.0f);
    // return 7.0f + ((2.5f - voltage) / 0.18f);  // calibrate with pH 4 & 7 buffers
    return 7.0f;
#endif
}

float readTurbidity() {
#if USE_SIMULATED_SENSORS
    const float baseTurbidity = 14.0f + 3.0f * sinf(sampleCounter * 0.05f);
    float value = baseTurbidity + sampleNoise(1.5f);
    if (shouldSpike(0.06f)) {
        // Occasional stirred sediment / debris spike
        value += 45.0f + randUnit() * 40.0f;
    }
    return clampf(value, 0.0f, 1000.0f);
#else
    // Real turbidity sensor (voltage -> NTU)
    // int raw = analogRead(PIN_TURBIDITY_ANALOG);
    // float voltage = raw * (3.3f / 4095.0f);
    // Convert voltage to NTU per sensor datasheet / calibration curve.
    return 0.0f;
#endif
}

float readTDS() {
#if USE_SIMULATED_SENSORS
    const float baseTDS = 235.0f + 15.0f * cosf(sampleCounter * 0.04f);
    float value = baseTDS + sampleNoise(6.0f);
    if (shouldSpike(0.05f)) {
        // Occasional runoff / bubble spike
        value += 160.0f + randUnit() * 140.0f;
    }
    return clampf(value, 0.0f, 2000.0f);
#else
    // Real TDS sensor (temperature-compensated conductivity -> ppm)
    // int raw = analogRead(PIN_TDS_ANALOG);
    // float voltage = raw * (3.3f / 4095.0f);
    // Apply temperature compensation using readTemp() and polynomial fit.
    return 0.0f;
#endif
}

float readTemp() {
#if USE_SIMULATED_SENSORS
    const float baseTemp = 24.6f + 0.4f * sinf(sampleCounter * 0.02f);
    float value = baseTemp + sampleNoise(0.15f);
    if (shouldSpike(0.03f)) {
        // Occasional electrical glitch
        value += (randUnit() > 0.5f ? 5.5f : -4.5f);
    }
    return clampf(value, -5.0f, 60.0f);
#else
    // Real DS18B20 waterproof temperature sensor
    // sensors.requestTemperatures();
    // return sensors.getTempCByIndex(0);
    return 25.0f;
#endif
}

WaterReading readAllSensors() {
    WaterReading r;
    r.ph = readPH();
    r.turbidity = readTurbidity();
    r.tds = readTDS();
    r.temp = readTemp();
    return r;
}
