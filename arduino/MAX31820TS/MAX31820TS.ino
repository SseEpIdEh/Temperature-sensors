// MAX31820 1-Wire temperature sensor: read, filter, and log over serial.
//
// Wiring (see images/max31820_circuit.png and the note in README.md):
//   MAX31820 GND  -> Arduino GND
//   MAX31820 DQ   -> Arduino D2, plus a 4.7 kOhm pull-up resistor to VDD
//   MAX31820 VDD  -> Arduino 3.3V
// The diagram uses 5V. The datasheet lists VDD as 3.0 V to 3.7 V, so 3.3V
// keeps the part in spec. See the note in README.md.
//
// Libraries (Arduino IDE: Tools > Manage Libraries):
//   OneWire, DallasTemperature
//
// Output: one CSV line per sample, so you can save it and run
// dsp/analyze_log.py on it:
//   time_ms,temp_C,temp_C_avg,temp_C_lowpass
// Lines that start with '#' are comments; the Python script skips them.

#include <OneWire.h>
#include <DallasTemperature.h>
#include "SimpleFilters.h"

#define ONE_WIRE_BUS 2
const unsigned long SAMPLE_PERIOD_MS = 1000;  // 12-bit conversion takes up to 750 ms

// Set to 1 to print "name:value" pairs for the Arduino Serial Plotter
// instead of CSV for logging.
#define PLOTTER_MODE 0

OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature sensors(&oneWire);

MovingAverage<5> movingAvg;              // average of the last 5 samples (5 s)
LowPass lowPass(LowPass::alphaFor(0.05, SAMPLE_PERIOD_MS / 1000.0));  // 0.05 Hz cutoff

unsigned long nextSampleMs = 0;

void setup() {
  Serial.begin(9600);
  sensors.begin();
  sensors.setResolution(12);  // 0.0625 C steps
#if !PLOTTER_MODE
  Serial.println("# MAX31820 temperature sensor ready");
  Serial.println("time_ms,temp_C,temp_C_avg,temp_C_lowpass");
#endif
}

void loop() {
  unsigned long now = millis();
  if ((long)(now - nextSampleMs) < 0) return;
  nextSampleMs = now + SAMPLE_PERIOD_MS;

  sensors.requestTemperatures();  // blocks until the conversion is done
  float tempC = sensors.getTempCByIndex(0);

  if (tempC == DEVICE_DISCONNECTED_C) {
    // Do not feed a bad reading into the filters.
    Serial.println("# sensor not found: check wiring and the pull-up resistor");
    return;
  }

  float avgC = movingAvg.update(tempC);
  float lpC = lowPass.update(tempC);

#if PLOTTER_MODE
  Serial.print("raw:");       Serial.print(tempC, 4);
  Serial.print(" avg:");      Serial.print(avgC, 4);
  Serial.print(" lowpass:");  Serial.println(lpC, 4);
#else
  Serial.print(now);          Serial.print(',');
  Serial.print(tempC, 4);     Serial.print(',');
  Serial.print(avgC, 4);      Serial.print(',');
  Serial.println(lpC, 4);
#endif
}
