# Temperature Sensors with Arduino, plus Simple Signal Processing

Two temperature sensors on an Arduino, and a small DSP toolkit for their logs:

* **LM35**, an analog sensor (10 mV per °C) read with the Arduino ADC.
* **MAX31820**, a digital 1-Wire sensor (0.0625 °C steps at 12 bits).

Both sketches filter the readings on the board and print a CSV log. A Python
script then filters the saved log again, plots raw vs filtered, and takes an
FFT of the noise to show where it comes from.

The same steps apply to other slow, noisy sensors, such as capacitance or
impedance sensing on a lab-on-a-chip. See
[docs/dsp_and_lab_on_a_chip.md](docs/dsp_and_lab_on_a_chip.md).

## Folder layout

```
arduino/
  LM35TS/           LM35TS.ino + SimpleFilters.h
  MAX31820TS/       MAX31820TS.ino + SimpleFilters.h (same filter file)
dsp/
  dsp_filters.py    moving average, low-pass, Butterworth, FFT helpers
  analyze_log.py    filter a saved log, print a summary, save a plot
  log_serial.py     save the Arduino serial output to a file
  make_synthetic_log.py   fake LM35 log for testing without hardware
  requirements.txt
data/
  sample_synthetic_lm35.csv   synthetic sample log (not a measurement)
docs/
  dsp_and_lab_on_a_chip.md
  images/           plots
images/             circuit diagrams
tests/              unit tests (no hardware needed)
```

## Hardware

| Part | Qty | Notes |
|---|---|---|
| Arduino UNO, Nano or Mega | 1 | 5 V board |
| LM35 (TO-92) | 1 | |
| MAX31820 (TO-92) | 1 | |
| 4.7 kΩ resistor | 1 | pull-up for the 1-Wire data line |
| Breadboard and jumper wires | | |

### LM35 wiring

Flat face toward you, pins from left to right:

| LM35 pin | Arduino |
|---|---|
| 1, +Vs | 5V |
| 2, Vout | A0 |
| 3, GND | GND |

![LM35 circuit](images/lm35_circuit.png)

### MAX31820 wiring

Flat face toward you, pins from left to right:

| MAX31820 pin | Arduino |
|---|---|
| 1, GND | GND |
| 2, DQ (data) | D2, and 4.7 kΩ to VDD |
| 3, VDD | 3.3V (see note) |

![MAX31820 circuit](images/max31820_circuit.png)

**Note on supply voltage.** The diagram shows the sensor on 5V. The MAX31820
datasheet lists a supply range of 3.0 V to 3.7 V, so 3.3V keeps it in spec.
Connect both VDD and the pull-up resistor to the 3.3V pin. (The DS18B20 is a
close cousin that is rated for 5 V, if you want to stay at 5 V.)

## Setup

1. Install the [Arduino IDE](https://www.arduino.cc/en/software).
2. For the MAX31820: Tools > Manage Libraries, then install **OneWire** and
   **DallasTemperature**.
3. Open `arduino/LM35TS/LM35TS.ino` or `arduino/MAX31820TS/MAX31820TS.ino`.
   Each sketch sits in its own folder, as the IDE expects.
4. Pick your board and port, then Upload.
5. For the Python part (Python 3.9 or newer):

   ```
   pip install -r dsp/requirements.txt
   ```

## How to run

### 1. Watch it live

Open the Serial Monitor at 9600 baud. Each line is:

```
time_ms,temp_C,temp_C_avg,temp_C_lowpass
```

For the Serial Plotter, set `#define PLOTTER_MODE 1` at the top of the sketch
and upload again. It then prints `raw`, `avg` and `lowpass` as three lines.

### 2. Save a log

Close the Serial Monitor first, then:

```
python dsp/log_serial.py --port /dev/cu.usbmodem14101 --out data/my_lm35.csv --seconds 300
```

Use the port name from Tools > Port (on Windows it looks like `COM3`).
Warm the sensor with your fingers for a minute in the middle of the run, so
the log has a real change in it.

### 3. Filter and plot it

```
python dsp/analyze_log.py data/my_lm35.csv
```

Options: `--column` (which column to filter), `--window` (moving average
length), `--cutoff` (low-pass cutoff in Hz). The plot is saved next to the log.

Old logs from the earlier sketches (`Temperature: 23.4 °C` lines) also work.
Add `--period 0.5` so the script knows the time between readings.

### 4. Run the tests

```
python -m pytest tests
```

## What the filters do

| Filter | Where | What it does | Cost |
|---|---|---|---|
| Oversampling (16 reads) | LM35 sketch | averages quick ADC reads | slower read |
| Moving average | board and PC | mean of the last N samples; random noise drops by about √N | lags by about N/2 samples |
| First-order low-pass | board and PC | `y += alpha * (x - y)`, cutoff set in Hz | lags; heavier smoothing = more lag |
| Butterworth (zero lag) | PC only | runs forward and backward, so no lag | needs the whole log, so not live |
| FFT of the noise | PC only | shows which frequencies the noise is made of | |

`SimpleFilters.h` is plain C++. A test compiles it on the PC and checks that
it gives the same numbers as the Python filters.

## Sample output (synthetic data)

This is **not** a hardware measurement. It comes from
`dsp/make_synthetic_log.py`, which copies what the LM35 sketch does
(16 reads of a 10-bit ADC, 2 samples per second) on a made-up curve: 22 °C,
warmed to about 30 °C, then cooling. It adds random noise and a steady
0.3 Hz wobble on purpose.

```
$ python dsp/analyze_log.py data/sample_synthetic_lm35.csv
Samples:            600 over 299.5 s (2 Hz)
Noise std, raw:            0.2215
Noise std, moving average: 0.1421
Noise std, low-pass:       0.1382
Strongest tone in noise:   0.300 Hz, amplitude 0.3008
```

![Synthetic LM35 log: raw vs filtered, noise, and FFT](docs/images/sample_synthetic_lm35_dsp.png)

The FFT finds the 0.3 Hz wobble at the right frequency and size. The
filters reduce the noise, and you can see them run a little behind the
real curve when the temperature changes fast.

## Sensor notes

* **LM35:** with a 5 V reference, one ADC step is about 0.49 °C. Averaging
  16 reads helps a little. For finer steps, `analogReference(INTERNAL)` on an
  UNO uses 1.1 V (about 0.11 °C per step, up to about 110 °C); change `VREF`
  in the sketch to match.
* **MAX31820:** a 12-bit reading takes up to 750 ms, so the sketch samples
  once per second. If the sensor is not found, it prints a `#` comment line
  instead of a bad number.
