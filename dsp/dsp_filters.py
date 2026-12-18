"""Small DSP helpers for temperature logs (and any other slow, noisy sensor).

Everything here works on plain NumPy arrays. The two causal filters
(moving_average and low_pass) do exactly what arduino/*/SimpleFilters.h
does on the board, so you can compare PC results and board results.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

import numpy as np
from scipy import signal


# ---------------------------------------------------------------------------
# Reading logs
# ---------------------------------------------------------------------------

_OLD_STYLE = re.compile(r"Temperature:\s*(-?\d+(?:\.\d+)?)")


def load_log(path: str | Path, sample_period_s: float | None = None) -> dict[str, np.ndarray]:
    """Read a serial log saved from the Arduino.

    Two formats work:
      1. CSV with a header line, e.g. "time_ms,temp_C,temp_C_avg,temp_C_lowpass".
         Lines that start with '#' are skipped.
      2. The older text output, e.g. "Temperature: 23.4 °C". Only the
         temperature is read, so pass sample_period_s to get a time axis.

    Returns a dict of column name -> array. There is always a "time_s" column.
    """
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith("#")]

    header_idx = next((i for i, ln in enumerate(lines) if "," in ln and _is_header(ln)), None)
    if header_idx is not None:
        return _load_csv(lines[header_idx:], sample_period_s)

    temps = [float(m.group(1)) for ln in lines if (m := _OLD_STYLE.search(ln))]
    if not temps:
        raise ValueError(f"No readings found in {path}")
    dt = sample_period_s if sample_period_s else 1.0
    temp = np.array(temps)
    return {"time_s": np.arange(len(temp)) * dt, "temp_C": temp}


def _is_header(line: str) -> bool:
    fields = [f.strip() for f in line.split(",")]
    return all(not _is_number(f) for f in fields)


def _is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def _load_csv(lines: list[str], sample_period_s: float | None) -> dict[str, np.ndarray]:
    reader = csv.reader(io.StringIO("\n".join(lines)))
    header = [h.strip() for h in next(reader)]
    rows = []
    for row in reader:
        # Skip half-written lines (common when you unplug mid-line).
        if len(row) != len(header) or not all(_is_number(v) for v in row):
            continue
        rows.append([float(v) for v in row])
    if not rows:
        raise ValueError("CSV header found but no complete data rows")
    data = np.array(rows)
    out = {name: data[:, i] for i, name in enumerate(header)}
    if "time_s" not in out:
        if "time_ms" in out:
            out["time_s"] = (out["time_ms"] - out["time_ms"][0]) / 1000.0
        else:
            dt = sample_period_s if sample_period_s else 1.0
            out["time_s"] = np.arange(len(rows)) * dt
    return out


def sample_rate(time_s: np.ndarray) -> float:
    """Sample rate in Hz from a time column (uses the median step)."""
    steps = np.diff(time_s)
    if len(steps) == 0 or np.median(steps) <= 0:
        raise ValueError("Need at least two increasing time stamps")
    return 1.0 / float(np.median(steps))


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------

def moving_average(x: np.ndarray, n: int) -> np.ndarray:
    """Causal moving average of the last n samples (same as the Arduino code).

    At the start, when fewer than n samples exist, it averages what it has.
    """
    x = np.asarray(x, dtype=float)
    if n < 1:
        raise ValueError("n must be at least 1")
    csum = np.cumsum(np.insert(x, 0, 0.0))
    out = np.empty_like(x)
    for i in range(len(x)):
        start = max(0, i + 1 - n)
        out[i] = (csum[i + 1] - csum[start]) / (i + 1 - start)
    return out


def alpha_for(cutoff_hz: float, sample_period_s: float) -> float:
    """Smoothing factor of a first-order low-pass for a given cutoff."""
    rc = 1.0 / (2.0 * np.pi * cutoff_hz)
    return sample_period_s / (rc + sample_period_s)


def low_pass(x: np.ndarray, alpha: float) -> np.ndarray:
    """First-order low-pass (exponential moving average), causal.

    y[n] = y[n-1] + alpha * (x[n] - y[n-1]), starting at y[0] = x[0].
    """
    x = np.asarray(x, dtype=float)
    y = np.empty_like(x)
    if len(x) == 0:
        return y
    y[0] = x[0]
    for i in range(1, len(x)):
        y[i] = y[i - 1] + alpha * (x[i] - y[i - 1])
    return y


def butter_low_pass(x: np.ndarray, fs: float, cutoff_hz: float, order: int = 2) -> np.ndarray:
    """Butterworth low-pass run forward and backward (zero lag).

    This only works offline, on a saved log, because it looks at future
    samples. That is why it has no lag while the board filters do.
    """
    sos = signal.butter(order, cutoff_hz, btype="low", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, np.asarray(x, dtype=float))


# ---------------------------------------------------------------------------
# Noise and spectrum
# ---------------------------------------------------------------------------

def amplitude_spectrum(x: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """One-sided amplitude spectrum of x, after removing the mean.

    A Hann window reduces leakage between bins. The scale is set so a sine
    of amplitude A shows a peak of about A.
    """
    x = np.asarray(x, dtype=float) - np.mean(x)
    n = len(x)
    win = np.hanning(n)
    spec = np.abs(np.fft.rfft(x * win)) * 2.0 / np.sum(win)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    return freqs, spec


def strongest_tone(x: np.ndarray, fs: float, min_hz: float = 0.0) -> tuple[float, float]:
    """Frequency (Hz) and amplitude of the biggest peak above min_hz."""
    freqs, spec = amplitude_spectrum(x, fs)
    mask = freqs > min_hz
    i = int(np.argmax(spec[mask]))
    return float(freqs[mask][i]), float(spec[mask][i])


def noise_std(x: np.ndarray, reference: np.ndarray) -> float:
    """Standard deviation of x around a reference curve."""
    return float(np.std(np.asarray(x) - np.asarray(reference)))
