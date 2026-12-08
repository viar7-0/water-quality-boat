#pragma once

struct WaterReading {
    float ph;         // pH units (0 - 14, typical freshwater ~6.5 - 8.5)
    float turbidity;  // NTU (Nephelometric Turbidity Units)
    float tds;        // ppm (Total Dissolved Solids)
    float temp;       // degrees Celsius
};

// Initialize ADC pins or sensor buses.
void initSensors();

// Individual sensor readers.
// When USE_SIMULATED_SENSORS == 1, each returns a realistic baseline + noise
// with occasional transient spikes. Replace only the body of each function
// (in the #else branch) when integrating physical sensors.
float readPH();
float readTurbidity();
float readTDS();
float readTemp();

// Convenience helper to sample all 4 sensors together.
WaterReading readAllSensors();
