"""Read five fingertip ADC channels from the Pico's USB port as CSV."""

import argparse
import csv
import sys
import time

import serial


def parse_frame(line):
    if not line.endswith(b"\n"):
        return None
    fields = line.rstrip(b"\r\n").split(b",")
    if len(fields) != 8 or fields[0] != b"FSR5":
        return None
    if not all(field.isdigit() for field in fields[1:]):
        return None
    seq, device_ms, *values = map(int, fields[1:])
    if any(value > 1023 for value in values):
        return None
    return (seq, device_ms, *values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", help="Explicit Pico serial path, preferably /dev/serial/by-id/...")
    parser.add_argument("--samples", type=int, help="Exit after this many valid samples")
    args = parser.parse_args()
    if args.samples is not None and args.samples < 1:
        parser.error("--samples must be positive")

    writer = csv.writer(sys.stdout, lineterminator="\n")
    try:
        with serial.Serial(args.port, 115200, timeout=0.2, exclusive=True) as port:
            writer.writerow(["host_monotonic_ns", "sequence", "device_ms",
                             "thumb", "index", "middle", "ring", "little"])
            count = 0
            last_frame = time.monotonic()
            while args.samples is None or count < args.samples:
                frame = parse_frame(port.read_until(b"\n", size=160))
                if frame is None:
                    if time.monotonic() - last_frame > 3:
                        sys.exit("No valid FSR5 frame for 3 seconds. Check Pico port and main.py.")
                    continue
                received_ns = time.monotonic_ns()
                last_frame = time.monotonic()
                writer.writerow((received_ns, *frame))
                sys.stdout.flush()
                count += 1
    except serial.SerialException as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
