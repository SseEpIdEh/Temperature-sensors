"""Save the Arduino's serial output to a file.

Usage:
    python dsp/log_serial.py --port /dev/cu.usbmodem14101 --out data/my_log.csv
    python dsp/log_serial.py --port COM3 --out data/my_log.csv --seconds 300

Close the Arduino IDE Serial Monitor first; only one program can use the port.
Find the port name in the Arduino IDE under Tools > Port.
Stop with Ctrl+C, or use --seconds.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import serial  # pip install pyserial


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", required=True)
    p.add_argument("--baud", type=int, default=9600)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seconds", type=float, default=None, help="stop after this many seconds")
    args = p.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    count = 0
    with serial.Serial(args.port, args.baud, timeout=1) as ser, args.out.open("w", encoding="utf-8") as f:
        # Opening the port resets most Arduino boards; the sketch prints its
        # header again after the reset, so the file starts clean.
        try:
            while args.seconds is None or time.monotonic() - start < args.seconds:
                line = ser.readline().decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                f.write(line + "\n")
                f.flush()
                count += 1
                print(line)
        except KeyboardInterrupt:
            pass
    print(f"Saved {count} lines to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
