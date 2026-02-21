#!/usr/bin/env python3
"""
Minimal PCD8544 (Nokia 5110) driver.

Target display: 84x48 pixels (buffer is 504 bytes).
"""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(frozen=True)
class PCD8544Pins:
    sclk: int
    din: int
    dc: int
    ce: int
    rst: int
    bl: int | None = None


class PCD8544:
    WIDTH = 84
    HEIGHT = 48
    PAGES = HEIGHT // 8
    BUFSZ = WIDTH * PAGES  # 504

    def __init__(self, pins: PCD8544Pins, *, contrast: int = 0xB1, bias: int = 0x13, temp_coeff: int = 0x06):
        self.pins = pins
        self.contrast = contrast & 0xFF
        self.bias = bias & 0xFF
        self.temp_coeff = temp_coeff & 0xFF

        import RPi.GPIO as GPIO  # type: ignore

        self.GPIO = GPIO
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)

        # Best-effort release in case a previous run crashed and left lines claimed
        # (lgpio can otherwise raise "GPIO busy" on GPIO.setup()).
        try:
            pins_to_clean = [pins.sclk, pins.din, pins.dc, pins.ce, pins.rst] + ([] if pins.bl is None else [pins.bl])
            GPIO.cleanup(pins_to_clean)
        except Exception:
            pass

        for p in [pins.sclk, pins.din, pins.dc, pins.ce, pins.rst]:
            GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)

        if pins.bl is not None:
            GPIO.setup(pins.bl, GPIO.OUT, initial=GPIO.HIGH)

        self._reset()
        self._init_lcd()

    def close(self) -> None:
        # Release claimed lines so repeated runs won't hit "GPIO busy".
        try:
            if self.pins.bl is not None:
                self.GPIO.output(self.pins.bl, self.GPIO.LOW)
            self.GPIO.cleanup([self.pins.sclk, self.pins.din, self.pins.dc, self.pins.ce, self.pins.rst] + ([] if self.pins.bl is None else [self.pins.bl]))
        except Exception:
            pass

    def backlight(self, on: bool) -> None:
        if self.pins.bl is None:
            return
        self.GPIO.output(self.pins.bl, self.GPIO.HIGH if on else self.GPIO.LOW)

    def _reset(self) -> None:
        self.GPIO.output(self.pins.rst, self.GPIO.LOW)
        time.sleep(0.05)
        self.GPIO.output(self.pins.rst, self.GPIO.HIGH)
        time.sleep(0.05)

    def _write_byte(self, is_data: bool, b: int) -> None:
        GPIO = self.GPIO
        GPIO.output(self.pins.dc, GPIO.HIGH if is_data else GPIO.LOW)
        GPIO.output(self.pins.ce, GPIO.LOW)  # active low
        self._shift_out_byte(b & 0xFF)
        GPIO.output(self.pins.ce, GPIO.HIGH)

    def _shift_out_byte(self, b: int) -> None:
        GPIO = self.GPIO
        # Shift out MSB first.
        for i in range(8):
            bit = (b & (0x80 >> i)) != 0
            GPIO.output(self.pins.din, GPIO.HIGH if bit else GPIO.LOW)
            GPIO.output(self.pins.sclk, GPIO.HIGH)
            # Short pulse; avoid too-fast toggling on Python.
            GPIO.output(self.pins.sclk, GPIO.LOW)

    def _write_bytes(self, is_data: bool, data: bytes | bytearray) -> None:
        """
        Faster bulk write: keep CE asserted while streaming bytes.
        This reduces per-byte GPIO overhead and noticeably improves refresh speed,
        which reduces visible tearing during animations.
        """
        GPIO = self.GPIO
        GPIO.output(self.pins.dc, GPIO.HIGH if is_data else GPIO.LOW)
        GPIO.output(self.pins.ce, GPIO.LOW)
        for b in data:
            self._shift_out_byte(int(b) & 0xFF)
        GPIO.output(self.pins.ce, GPIO.HIGH)

    def cmd(self, b: int) -> None:
        self._write_bytes(False, bytes([b & 0xFF]))

    def data(self, b: int) -> None:
        self._write_bytes(True, bytes([b & 0xFF]))

    def _init_lcd(self) -> None:
        # Datasheet init sequence.
        # Enter extended instruction set
        self.cmd(0x21)
        # Temperature control
        self.cmd(self.temp_coeff)
        # Bias system
        self.cmd(self.bias)
        # Set Vop (contrast)
        self.cmd(self.contrast)
        # Back to basic instruction set
        self.cmd(0x20)
        # Normal display mode
        self.cmd(0x0C)

    def set_xy(self, x: int, page: int) -> None:
        x = max(0, min(self.WIDTH - 1, int(x)))
        page = max(0, min(self.PAGES - 1, int(page)))
        self.cmd(0x80 | x)
        self.cmd(0x40 | page)

    def clear(self) -> None:
        self.set_xy(0, 0)
        self._write_bytes(True, bytes([0x00]) * self.BUFSZ)

    def display(self, buf: bytes | bytearray) -> None:
        if len(buf) != self.BUFSZ:
            raise ValueError(f"buf must be {self.BUFSZ} bytes, got {len(buf)}")
        # Avoid per-byte CE/DC toggles; stream whole buffer.
        self._write_bytes(False, bytes([0x80 | 0, 0x40 | 0]))  # set_xy(0,0)
        self._write_bytes(True, buf)


@dataclass(frozen=True)
class PCD8544SPIPins:
    dc: int
    rst: int
    bl: int | None = None


class PCD8544SPI:
    """
    Hardware-SPI implementation (via spidev) for much higher refresh throughput.
    Uses GPIO only for DC/RST/BL; chip-select is handled by the SPI controller (CE0/CE1).
    """

    WIDTH = PCD8544.WIDTH
    HEIGHT = PCD8544.HEIGHT
    PAGES = PCD8544.PAGES
    BUFSZ = PCD8544.BUFSZ

    def __init__(
        self,
        pins: PCD8544SPIPins,
        *,
        spi_bus: int = 0,
        spi_device: int = 0,
        spi_hz: int = 4_000_000,
        contrast: int = 0xB1,
        bias: int = 0x13,
        temp_coeff: int = 0x06,
    ):
        self.pins = pins
        self.contrast = contrast & 0xFF
        self.bias = bias & 0xFF
        self.temp_coeff = temp_coeff & 0xFF

        try:
            import spidev  # type: ignore
        except Exception as e:
            raise RuntimeError("spidev python module not available (install python3-spidev)") from e

        import RPi.GPIO as GPIO  # type: ignore

        self.GPIO = GPIO
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)

        try:
            pins_to_clean = [pins.dc, pins.rst] + ([] if pins.bl is None else [pins.bl])
            GPIO.cleanup(pins_to_clean)
        except Exception:
            pass

        for p in [pins.dc, pins.rst]:
            GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)
        if pins.bl is not None:
            GPIO.setup(pins.bl, GPIO.OUT, initial=GPIO.HIGH)

        spi = spidev.SpiDev()
        spi.open(int(spi_bus), int(spi_device))
        spi.max_speed_hz = int(spi_hz)
        spi.mode = 0
        self.spi = spi

        self._reset()
        self._init_lcd()

    def close(self) -> None:
        try:
            self.spi.close()
        except Exception:
            pass
        try:
            if self.pins.bl is not None:
                self.GPIO.output(self.pins.bl, self.GPIO.LOW)
            self.GPIO.cleanup([self.pins.dc, self.pins.rst] + ([] if self.pins.bl is None else [self.pins.bl]))
        except Exception:
            pass

    def backlight(self, on: bool) -> None:
        if self.pins.bl is None:
            return
        self.GPIO.output(self.pins.bl, self.GPIO.HIGH if on else self.GPIO.LOW)

    def _reset(self) -> None:
        self.GPIO.output(self.pins.rst, self.GPIO.LOW)
        time.sleep(0.05)
        self.GPIO.output(self.pins.rst, self.GPIO.HIGH)
        time.sleep(0.05)

    def _spi_write(self, data: bytes | bytearray) -> None:
        if hasattr(self.spi, "writebytes2"):
            self.spi.writebytes2(data)  # type: ignore[attr-defined]
        else:
            self.spi.xfer2(list(data))

    def _write_bytes(self, is_data: bool, data: bytes | bytearray) -> None:
        self.GPIO.output(self.pins.dc, self.GPIO.HIGH if is_data else self.GPIO.LOW)
        self._spi_write(data)

    def cmd(self, b: int) -> None:
        self._write_bytes(False, bytes([b & 0xFF]))

    def data(self, b: int) -> None:
        self._write_bytes(True, bytes([b & 0xFF]))

    def _init_lcd(self) -> None:
        self.cmd(0x21)
        self.cmd(self.temp_coeff)
        self.cmd(self.bias)
        self.cmd(self.contrast)
        self.cmd(0x20)
        self.cmd(0x0C)

    def clear(self) -> None:
        self._write_bytes(False, bytes([0x80 | 0, 0x40 | 0]))
        self._write_bytes(True, bytes([0x00]) * self.BUFSZ)

    def display(self, buf: bytes | bytearray) -> None:
        if len(buf) != self.BUFSZ:
            raise ValueError(f"buf must be {self.BUFSZ} bytes, got {len(buf)}")
        self._write_bytes(False, bytes([0x80 | 0, 0x40 | 0]))
        self._write_bytes(True, buf)
