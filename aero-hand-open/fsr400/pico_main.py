"""MicroPython on a Raspberry Pi Pico (RP2040). Install as main.py."""

import time
from machine import Pin, SPI


FRAME_MS = 10


def main():
    cs = Pin(17, Pin.OUT, value=1)
    spi = SPI(0, baudrate=100_000, polarity=0, phase=0,
              sck=Pin(18), mosi=Pin(19), miso=Pin(16))
    tx = bytearray([1, 0, 0])
    rx = bytearray(3)
    values = [0] * 5
    seq = 0
    elapsed_ms = 0
    last_start = time.ticks_ms()

    while True:
        start = time.ticks_ms()
        elapsed_ms += time.ticks_diff(start, last_start)
        last_start = start
        for channel in range(5):
            tx[1] = (8 + channel) << 4  # Single-ended, CH0 through CH4.
            cs(0)
            try:
                spi.write_readinto(tx, rx)
            finally:
                cs(1)
            values[channel] = ((rx[1] & 3) << 8) | rx[2]

        print("FSR5,%d,%d,%d,%d,%d,%d,%d" % (
            seq, elapsed_ms, values[0], values[1], values[2], values[3], values[4]
        ))
        seq += 1
        remaining_ms = FRAME_MS - time.ticks_diff(time.ticks_ms(), start)
        if remaining_ms > 0:
            time.sleep_ms(remaining_ms)


if __name__ == "__main__":
    main()
