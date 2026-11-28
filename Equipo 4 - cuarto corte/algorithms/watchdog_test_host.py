#!/usr/bin/env python3
"""SOFIA Corte 4: host helper for the watchdog link-loss test (review R3.1).

Firmware: SOFIA_Trapezoidal_Watchdog_Prototipo.ino (1500-ms command timeout).
IMPORTANT: power the ESP32 from J3 (+5V_LOGICA) as well as USB, so that
unplugging the USB cable removes ONLY the command link, not the controller.
Servo rail on its own 5-V supply, as usual.

What this script does:
  1) sends ARM, then CIRCLE (bounded +/-15 deg motion, firmware limits apply);
  2) keeps the link alive with PING every 500 ms and prints a timestamp;
  3) you unplug the USB cable during the motion while filming at high fps;
  4) the script stops when the port disappears.
Measure on the video (frame-by-frame) from the frame where the connector
leaves the socket to the last frame with servo motion, and write the frame
numbers and fps into documents/mediciones_corte4/watchdog.csv.
After each trial: reconnect USB, check STATUS shows timeout=1, re-run.

Usage:  pip install pyserial
        python watchdog_test_host.py COM5        (Windows)
        python watchdog_test_host.py /dev/ttyUSB0 (Linux/macOS)
"""
import sys
import time

import serial  # pyserial

PORT = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'
PING_S = 0.5


def send(ser, cmd):
    ser.write((cmd + '\n').encode())
    ser.flush()


def main():
    ser = serial.Serial(PORT, 115200, timeout=0.05)
    time.sleep(2.0)                 # ESP32 may reset when the port opens
    ser.reset_input_buffer()
    for cmd in ('STATUS', 'ARM', 'CIRCLE'):
        send(ser, cmd)
        time.sleep(0.3)
        print(ser.read(ser.in_waiting or 1).decode(errors='replace').strip())
    print('Motion running. Keep filming and UNPLUG the USB cable now.')
    t0 = time.monotonic()
    try:
        while True:
            send(ser, 'PING')
            time.sleep(PING_S)
            data = ser.read(ser.in_waiting or 1).decode(errors='replace').strip()
            if data:
                print(f'{time.monotonic() - t0:7.2f} s  {data}')
    except (serial.SerialException, OSError):
        print(f'{time.monotonic() - t0:7.2f} s  port lost (cable unplugged). '
              'Stop the video and measure frames.')


if __name__ == '__main__':
    main()
