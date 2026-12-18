// LM35 temperature sensor: read, filter, and log over serial.
//
// Wiring (see images/lm35_circuit.png):
//   LM35 +Vs  -> Arduino 5V
//   LM35 Vout -> Arduino A0
//   LM35 GND  -> Arduino GND
//
// Output: one CSV line per sample, so you can save it and run
// dsp/analyze_log.py on it:
//   time_ms,temp_C,temp_C_avg,temp_C_lowpass
// Lines that start with '#' are comments; the Python script skips them.

#include "SimpleFilters.h"

const int SENSOR_PIN = A0;
const float VREF = 5.0;                  // ADC reference voltage (default on UNO)
const int ADC_STEPS = 1024;              // 10-bit ADC
const unsigned long SAMPLE_PERIOD_MS = 500;  // one sample every 0.5 s (2 Hz)
const int READS_PER_SAMPLE = 16;         // average 16 quick ADC reads per sample

// Set to 1 to print "name:value" pairs for the Arduino Serial Plotter
// instead of CSV for logging.
#define PLOTTER_MODE 0

MovingAverage<8> movingAvg;              // average of the last 8 samples (4 s)
LowPass lowPass(LowPass::alphaFor(0.1, SAMPLE_PERIOD_MS / 1000.0));  // 0.1 Hz cutoff

unsigned long nextSampleMs = 0;

float readTemperatureC() {
  // Oversampling: average several ADC reads. This is the first, cheapest
  // filter. It also smooths the 0.49 C step size of the 10-bit ADC a little.
  long total = 0;
  for (int i = 0; i < READS_PER_SAMPLE; i++) {
    total += analogRead(SENSOR_PIN);
  }
  float counts = (float)total / READS_PER_SAMPLE;
  float voltage = counts * VREF / ADC_STEPS;
  return voltage * 100.0;  // LM35: 10 mV per degree C
}

void setup() {
  Serial.begin(9600);
#if !PLOTTER_MODE
  Serial.println("# LM35 temperature sensor ready");
  Serial.println("time_ms,temp_C,temp_C_avg,temp_C_lowpass");
#endif
}

void loop() {
  unsigned long now = millis();
  if ((long)(now - nextSampleMs) < 0) return;  // wait for the next sample time
  nextSampleMs = now + SAMPLE_PERIOD_MS;        // fixed rate, not delay()

  float tempC = readTemperatureC();
  float avgC = movingAvg.update(tempC);
  float lpC = lowPass.update(tempC);

#if PLOTTER_MODE
  Serial.print("raw:");       Serial.print(tempC, 2);
  Serial.print(" avg:");      Serial.print(avgC, 2);
  Serial.print(" lowpass:");  Serial.println(lpC, 2);
#else
  Serial.print(now);          Serial.print(',');
  Serial.print(tempC, 3);     Serial.print(',');
  Serial.print(avgC, 3);      Serial.print(',');
  Serial.println(lpC, 3);
#endif
}
