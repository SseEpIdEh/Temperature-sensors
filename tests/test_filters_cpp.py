"""Check that the board filters (SimpleFilters.h) give the same numbers as
the Python filters. Compiles the header on the PC with g++; skipped if g++
is not installed. No Arduino needed.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dsp"))
import dsp_filters as dsp  # noqa: E402

HEADERS = [ROOT / "arduino" / "LM35TS" / "SimpleFilters.h",
           ROOT / "arduino" / "MAX31820TS" / "SimpleFilters.h"]

MAIN = r"""
#include <cstdio>
#include "SimpleFilters.h"
int main() {
  MovingAverage<8> ma;
  LowPass lp(LowPass::alphaFor(0.1f, 0.5f));
  float x;
  while (std::scanf("%f", &x) == 1) {
    std::printf("%.6f %.6f\n", ma.update(x), lp.update(x));
  }
  return 0;
}
"""


def test_both_sketch_folders_have_the_same_header():
    assert HEADERS[0].read_text() == HEADERS[1].read_text()


@pytest.mark.skipif(shutil.which("g++") is None, reason="g++ not installed")
def test_cpp_filters_match_python(tmp_path):
    src = tmp_path / "main.cpp"
    src.write_text(MAIN)
    exe = tmp_path / "filters"
    subprocess.run(["g++", "-std=c++11", "-I", str(HEADERS[0].parent), str(src), "-o", str(exe)], check=True)

    x = 22 + np.random.default_rng(7).normal(0, 0.5, 300)
    out = subprocess.run([str(exe)], input="\n".join(f"{v:.6f}" for v in x),
                         capture_output=True, text=True, check=True).stdout
    cpp = np.array([[float(v) for v in ln.split()] for ln in out.strip().splitlines()])

    py_ma = dsp.moving_average(x, 8)
    py_lp = dsp.low_pass(x, dsp.alpha_for(0.1, 0.5))
    # float (board) vs double (PC): agree to about 1e-4 C
    assert np.max(np.abs(cpp[:, 0] - py_ma)) < 1e-3
    assert np.max(np.abs(cpp[:, 1] - py_lp)) < 1e-3
