"""Tests for dsp/. All data here is synthetic (made in the test or by
dsp/make_synthetic_log.py). No hardware is needed.

Run:  python -m pytest tests
"""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dsp"))

import analyze_log  # noqa: E402
import dsp_filters as dsp  # noqa: E402
import make_synthetic_log as synth  # noqa: E402


def test_moving_average_cuts_white_noise_by_sqrt_n():
    rng = np.random.default_rng(0)
    x = rng.normal(0, 1, 20000)
    for n in (4, 9, 16):
        y = dsp.moving_average(x, n)[n:]  # skip the start-up part
        assert np.std(y) == pytest.approx(1 / np.sqrt(n), rel=0.1)


def test_moving_average_start_uses_available_samples():
    y = dsp.moving_average(np.array([2.0, 4.0, 6.0, 8.0]), 3)
    assert np.allclose(y, [2.0, 3.0, 4.0, 6.0])


def test_low_pass_step_reaches_63_percent_after_one_time_constant():
    fs = 100.0
    cutoff = 1.0
    alpha = dsp.alpha_for(cutoff, 1 / fs)
    x = np.ones(1000)
    x[0] = 0.0
    y = dsp.low_pass(x, alpha)
    rc_samples = fs / (2 * np.pi * cutoff)  # about 15.9 samples
    k = int(np.argmax(y >= 1 - np.exp(-1)))
    assert abs(k - rc_samples) <= 2


def test_butterworth_keeps_slow_signal_and_removes_fast_tone():
    fs = 10.0
    t = np.arange(0, 200, 1 / fs)
    slow = np.sin(2 * np.pi * 0.01 * t)
    fast = 0.5 * np.sin(2 * np.pi * 2.0 * t)
    y = dsp.butter_low_pass(slow + fast, fs, cutoff_hz=0.2)
    middle = slice(200, -200)  # ignore the edges
    assert np.max(np.abs(y[middle] - slow[middle])) < 0.02


def test_fft_finds_a_known_tone():
    fs = 2.0
    t = np.arange(0, 300, 1 / fs)
    x = 0.3 * np.sin(2 * np.pi * 0.3 * t) + np.random.default_rng(1).normal(0, 0.05, len(t))
    f, a = dsp.strongest_tone(x, fs)
    assert f == pytest.approx(0.3, abs=1 / 300)
    assert a == pytest.approx(0.3, rel=0.15)


def test_load_csv_skips_comments_and_broken_lines(tmp_path):
    p = tmp_path / "log.csv"
    p.write_text(
        "# LM35 temperature sensor ready\n"
        "time_ms,temp_C,temp_C_avg,temp_C_lowpass\n"
        "0,22.0,22.0,22.0\n"
        "500,22.5,22.25,22.1\n"
        "1000,23.0,22.5\n"          # cut off mid-line
        "1500,23.5,22.75,22.4\n"
    )
    log = dsp.load_log(p)
    assert np.allclose(log["temp_C"], [22.0, 22.5, 23.5])
    assert np.allclose(log["time_s"], [0.0, 0.5, 1.5])


def test_load_old_text_format(tmp_path):
    p = tmp_path / "old.txt"
    p.write_text("LM35 Temperature Sensor Ready\nvoltage: \n0.11\nTemperature: 21.5 °C\n21.5\nTemperature: 22.0 °C\n")
    log = dsp.load_log(p, sample_period_s=0.5)
    assert np.allclose(log["temp_C"], [21.5, 22.0])
    assert np.allclose(log["time_s"], [0.0, 0.5])


def test_filters_get_closer_to_truth_on_synthetic_log(tmp_path):
    log = synth.make_log(seed=3)
    truth = log["true_C"]
    rms = lambda x: float(np.sqrt(np.mean((x - truth) ** 2)))  # noqa: E731
    fs = synth.FS_HZ
    zero_lag = dsp.butter_low_pass(log["temp_C"], fs, 0.1)
    assert rms(log["temp_C_avg"]) < rms(log["temp_C"])
    assert rms(log["temp_C_lowpass"]) < rms(log["temp_C"])
    assert rms(zero_lag) < rms(log["temp_C_avg"])  # no lag beats lag


def test_analyze_runs_end_to_end_and_finds_the_wobble(tmp_path):
    p = tmp_path / "synthetic.csv"
    synth.write_log(synth.make_log(seed=5), p)
    png = tmp_path / "out.png"
    r = analyze_log.analyze(p, "temp_C", window=8, cutoff_hz=0.1, sample_period_s=None, out_png=png)
    assert png.exists() and png.stat().st_size > 10_000
    assert r["strongest_tone_hz"] == pytest.approx(0.3, abs=0.01)
    assert r["noise_std_moving_avg"] < r["noise_std_raw"]
    assert r["noise_std_low_pass"] < r["noise_std_raw"]
