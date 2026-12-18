"""Make a fake LM35 log, so the DSP code can be tested without hardware.

This is SYNTHETIC data. It is not a measurement. It copies what the LM35
sketch does (16 ADC reads per sample, 10-bit ADC at 5 V, 2 samples per
second) on top of a made-up temperature curve:

  * 22 C at rest, warmed to about 30 C (like holding the sensor), then cooling
  * random electrical noise on the sensor output (0.25 C)
  * a slow wobble at 0.3 Hz (0.3 C), standing in for any steady interference
  * the 0.49 C steps of the 10-bit ADC

The file also has a "true_C" column with the clean curve, so tests can check
that the filters really get closer to the truth.

Usage:
    python dsp/make_synthetic_log.py --out data/sample_synthetic_lm35.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dsp_filters as dsp  # noqa: E402

FS_HZ = 2.0
READS_PER_SAMPLE = 16
VREF = 5.0
ADC_STEPS = 1024


def true_temperature(t: np.ndarray) -> np.ndarray:
    """22 C, warm toward 30 C from 60 s to 180 s, then cool back."""
    temp = np.full_like(t, 22.0)
    tau = 25.0
    heat = (t >= 60) & (t < 180)
    temp[heat] = 22.0 + 8.0 * (1 - np.exp(-(t[heat] - 60) / tau))
    peak = 22.0 + 8.0 * (1 - np.exp(-(180 - 60) / tau))
    cool = t >= 180
    temp[cool] = 22.0 + (peak - 22.0) * np.exp(-(t[cool] - 180) / (2 * tau))
    return temp


def make_log(duration_s: float = 300.0, seed: int = 1,
             noise_c: float = 0.25, tone_hz: float = 0.3, tone_c: float = 0.3) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    t = np.arange(0, duration_s, 1 / FS_HZ)
    true_c = true_temperature(t)
    wobble = tone_c * np.sin(2 * np.pi * tone_hz * t)

    # 16 quick ADC reads per sample, each with its own noise, each rounded to
    # whole ADC counts, then averaged (what readTemperatureC() does).
    volts = (true_c + wobble)[:, None] / 100.0 + rng.normal(0, noise_c / 100.0, (len(t), READS_PER_SAMPLE))
    counts = np.clip(np.round(volts * ADC_STEPS / VREF), 0, ADC_STEPS - 1)
    raw_c = counts.mean(axis=1) * VREF / ADC_STEPS * 100.0

    avg = dsp.moving_average(raw_c, 8)
    lp = dsp.low_pass(raw_c, dsp.alpha_for(0.1, 1 / FS_HZ))
    return {"time_ms": np.round(t * 1000), "temp_C": raw_c, "temp_C_avg": avg,
            "temp_C_lowpass": lp, "true_C": true_c}


def write_log(log: dict[str, np.ndarray], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = list(log)
    with path.open("w", encoding="utf-8") as f:
        f.write("# SYNTHETIC LM35 log made by dsp/make_synthetic_log.py (not a measurement)\n")
        f.write(",".join(cols) + "\n")
        for i in range(len(log["time_ms"])):
            f.write(f"{int(log['time_ms'][i])}," + ",".join(f"{log[c][i]:.3f}" for c in cols[1:]) + "\n")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=Path("data/sample_synthetic_lm35.csv"))
    p.add_argument("--seconds", type=float, default=300.0)
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    write_log(make_log(args.seconds, args.seed), args.out)
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
