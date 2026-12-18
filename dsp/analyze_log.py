"""Filter a saved sensor log and look at its noise.

Usage:
    python dsp/analyze_log.py data/sample_synthetic_lm35.csv
    python dsp/analyze_log.py my_log.csv --column temp_C --window 8 --cutoff 0.1

What it does:
    1. Reads the log (CSV from the sketches, or the older "Temperature: x" text).
    2. Runs three filters on the raw column: moving average, first-order
       low-pass (same as on the board), and a zero-lag Butterworth.
    3. Treats "raw minus Butterworth" as the noise and takes its FFT.
    4. Prints a short summary and saves a plot next to the log.

The same steps work for any slow, noisy signal, for example a capacitance
or impedance log from a lab-on-a-chip: pass --column with that column's name.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # save to file, no window needed
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dsp_filters as dsp  # noqa: E402


def analyze(path: Path, column: str, window: int, cutoff_hz: float,
            sample_period_s: float | None, out_png: Path | None) -> dict:
    log = dsp.load_log(path, sample_period_s)
    if column not in log:
        raise SystemExit(f"Column '{column}' not in log. Columns: {', '.join(log)}")
    t = log["time_s"]
    raw = log[column]
    fs = dsp.sample_rate(t)
    if cutoff_hz >= fs / 2:
        raise SystemExit(f"--cutoff must be below half the sample rate ({fs / 2:.3g} Hz)")

    avg = dsp.moving_average(raw, window)
    lp = dsp.low_pass(raw, dsp.alpha_for(cutoff_hz, 1.0 / fs))
    smooth = dsp.butter_low_pass(raw, fs, cutoff_hz)
    noise = raw - smooth
    tone_hz, tone_amp = dsp.strongest_tone(noise, fs, min_hz=cutoff_hz)

    result = {
        "samples": len(raw),
        "duration_s": float(t[-1] - t[0]),
        "sample_rate_hz": fs,
        "noise_std_raw": dsp.noise_std(raw, smooth),
        "noise_std_moving_avg": dsp.noise_std(avg, smooth),
        "noise_std_low_pass": dsp.noise_std(lp, smooth),
        "strongest_tone_hz": tone_hz,
        "strongest_tone_amp": tone_amp,
    }

    if out_png is not None:
        _plot(t, raw, avg, lp, smooth, noise, fs, window, cutoff_hz, column, out_png, path.name)
        result["plot"] = str(out_png)
    return result


def _plot(t, raw, avg, lp, smooth, noise, fs, window, cutoff_hz, column, out_png, name):
    freqs, spec = dsp.amplitude_spectrum(noise, fs)
    fig, axes = plt.subplots(3, 1, figsize=(9, 9), constrained_layout=True)
    fig.suptitle(name)

    ax = axes[0]
    ax.plot(t, raw, color="0.7", lw=0.8, label="raw")
    ax.plot(t, avg, lw=1.4, label=f"moving average ({window} samples)")
    ax.plot(t, lp, lw=1.4, label=f"low-pass, {cutoff_hz:g} Hz (board filter)")
    ax.plot(t, smooth, "k--", lw=1.2, label="zero-lag Butterworth (PC only)")
    ax.set_xlabel("time (s)")
    ax.set_ylabel(column)
    ax.set_title("Raw vs filtered")
    ax.legend(fontsize=8, loc="best")

    ax = axes[1]
    ax.plot(t, noise, lw=0.8, color="tab:red")
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("time (s)")
    ax.set_ylabel(f"{column} - trend")
    ax.set_title(f"Noise (raw minus trend), std = {np.std(noise):.3g}")

    ax = axes[2]
    ax.semilogy(freqs[1:], spec[1:] + 1e-12, lw=1.0)
    ax.axvline(cutoff_hz, color="k", ls=":", lw=1, label=f"cutoff {cutoff_hz:g} Hz")
    ax.set_xlabel("frequency (Hz)")
    ax.set_ylabel("amplitude")
    ax.set_title("FFT of the noise")
    ax.legend(fontsize=8)

    fig.savefig(out_png, dpi=120)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("log", type=Path, help="saved serial log (.csv or .txt)")
    p.add_argument("--column", default="temp_C", help="column to filter (default temp_C)")
    p.add_argument("--window", type=int, default=8, help="moving average length in samples (default 8)")
    p.add_argument("--cutoff", type=float, default=0.1, help="low-pass cutoff in Hz (default 0.1)")
    p.add_argument("--period", type=float, default=None,
                   help="sample period in s, only for logs without a time column")
    p.add_argument("--plot", type=Path, default=None, help="where to save the plot (default: next to the log)")
    p.add_argument("--no-plot", action="store_true")
    args = p.parse_args(argv)

    out_png = None if args.no_plot else (args.plot or args.log.with_name(args.log.stem + "_dsp.png"))
    r = analyze(args.log, args.column, args.window, args.cutoff, args.period, out_png)

    print(f"Samples:            {r['samples']} over {r['duration_s']:.1f} s ({r['sample_rate_hz']:.3g} Hz)")
    print(f"Noise std, raw:            {r['noise_std_raw']:.4f}")
    print(f"Noise std, moving average: {r['noise_std_moving_avg']:.4f}")
    print(f"Noise std, low-pass:       {r['noise_std_low_pass']:.4f}")
    print(f"Strongest tone in noise:   {r['strongest_tone_hz']:.3f} Hz, amplitude {r['strongest_tone_amp']:.4f}")
    print("(Noise is measured around the zero-lag Butterworth trend. The board")
    print(" filters lag behind fast changes, so part of their number is lag, not noise.)")
    if out_png:
        print(f"Plot saved to {out_png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
