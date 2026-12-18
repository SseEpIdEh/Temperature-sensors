# How this DSP work connects to lab-on-a-chip sensing

The temperature sensors here are a small, safe place to practice the same
signal steps that a lab-on-a-chip needs. This page says how they line up.

## The chain is the same

Both setups follow the same path:

    sensor -> analog front end -> ADC -> noise -> filter -> decision

* Here the sensor is an LM35 or a MAX31820.
* On an EWOD chip the "sensor" is the capacitance or impedance between
  electrodes. A droplet on an electrode changes that value.

In both cases the raw numbers are noisy. In both cases you want to smooth the
noise without hiding the real change.

## Smoothing has a price: lag

* A moving average of N samples cuts random noise by about the square root
  of N. It also makes the output late by about half the window.
* A first-order low-pass does the same job with less memory. Lower cutoff
  means smoother output and more lag.

On the temperature board this lag does not matter much. On a chip it can.
When a droplet moves onto an electrode, the capacitance jumps. If the filter
is too heavy, the controller sees the jump late, and the next electrode fires
too early or too late. So you pick the cutoff from the fastest real change you
need to see. Try it here: warm the sensor with your hand and watch how far the
filtered lines fall behind the raw one in the plot.

## The FFT tells you where the noise comes from

`dsp/analyze_log.py` removes the slow trend and takes the FFT of what is left.
Random noise looks flat. A peak means something steady is adding to your
signal. On a chip, common sources are:

* mains pickup at 50 or 60 Hz,
* the high-voltage drive that moves the droplets, and its switching,
* PWM or a switching power supply nearby.

Once you know the frequency, you can remove it on purpose: a notch filter,
sampling in step with the drive, or better shielding and grounding.

In the synthetic sample log, the FFT finds the 0.3 Hz "interference" that was
put in on purpose, at the right frequency and size. That is the check that the
tool works before you trust it on real data.

## Impedance sensing is already DSP

To measure impedance you apply a sine wave and measure the response at that
same frequency. Picking out one frequency from a noisy signal is the same math
as one bin of the FFT here (this is what a lock-in amplifier or the Goertzel
method does). A good next step for this repo would be a small script that does
exactly that on a logged sine wave.

## How to try it on chip data

1. Save the chip readings as CSV with a header, for example
   `time_ms,cap_pF`. Lines starting with `#` are skipped.
2. Run:

       python dsp/analyze_log.py chip_log.csv --column cap_pF --cutoff 5 --window 4

   Pick `--cutoff` above the fastest real change you care about and below
   half the sample rate.
3. Look at the plot. Check how much noise drops, how much lag the filters
   add at a droplet step, and whether the FFT shows a peak you can explain.

## What has been tested

All results in this repo so far come from **synthetic** data
(`dsp/make_synthetic_log.py`) and the unit tests in `tests/`. No hardware
log has been run through it yet. The next step is to log a few minutes from
the real LM35 and MAX31820 and compare.
