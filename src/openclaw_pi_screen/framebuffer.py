#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Framebuffer:
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.height % 8 != 0:
            raise ValueError("height must be multiple of 8")
        self.pages = self.height // 8
        self.buf = bytearray(self.width * self.pages)

    def clear(self) -> None:
        for i in range(len(self.buf)):
            self.buf[i] = 0

    def _index(self, x: int, y: int) -> tuple[int, int]:
        page = y // 8
        bit = y % 8
        return page * self.width + x, bit

    def set_pixel(self, x: int, y: int, on: bool = True) -> None:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return
        idx, bit = self._index(x, y)
        mask = 1 << bit
        if on:
            self.buf[idx] |= mask
        else:
            self.buf[idx] &= (~mask) & 0xFF

    def get_pixel(self, x: int, y: int) -> int:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return 0
        idx, bit = self._index(x, y)
        return 1 if ((self.buf[idx] >> bit) & 1) else 0

    def blit_rows(self, src_w: int, src_h: int, rows: list[int], dst_x: int, dst_y: int, on: bool = True) -> None:
        """Blit a 1-bit image stored as per-row bitmasks (LSB = leftmost)."""
        if src_h != len(rows):
            raise ValueError("rows height mismatch")
        for sy in range(src_h):
            row = rows[sy]
            for sx in range(src_w):
                bit = (row >> sx) & 1
                if bit:
                    self.set_pixel(dst_x + sx, dst_y + sy, on)

    def rect(self, x0: int, y0: int, x1: int, y1: int, on: bool = True) -> None:
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        for x in range(x0, x1 + 1):
            self.set_pixel(x, y0, on)
            self.set_pixel(x, y1, on)
        for y in range(y0, y1 + 1):
            self.set_pixel(x0, y, on)
            self.set_pixel(x1, y, on)

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, on: bool = True) -> None:
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set_pixel(x, y, on)

    def fill_rect_dither(self, x0: int, y0: int, x1: int, y1: int, on: bool = True, phase: int = 0) -> None:
        """Fill rectangle with a simple 2x2 ordered dither (50% coverage)."""
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        phase &= 1
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                use = ((x + y + phase) & 1) == 0
                if use:
                    self.set_pixel(x, y, on)

    def fill_checker(self, block: int = 4) -> None:
        for y in range(self.height):
            for x in range(self.width):
                on = ((x // block) + (y // block)) % 2 == 0
                self.set_pixel(x, y, on)


# Minimal 5x7 font for the specific strings we need.
# Each glyph is 5 columns; LSB is top pixel in that column.
_GLYPH: dict[str, list[int]] = {
    " ": [0x00, 0x00, 0x00, 0x00, 0x00],
    "A": [0x7E, 0x11, 0x11, 0x11, 0x7E],
    "B": [0x7F, 0x49, 0x49, 0x49, 0x36],
    "C": [0x3E, 0x41, 0x41, 0x41, 0x22],
    "D": [0x7F, 0x41, 0x41, 0x22, 0x1C],
    "E": [0x7F, 0x49, 0x49, 0x49, 0x41],
    "F": [0x7F, 0x09, 0x09, 0x09, 0x01],
    "G": [0x3E, 0x41, 0x49, 0x49, 0x2E],
    "H": [0x7F, 0x08, 0x08, 0x08, 0x7F],
    "K": [0x7F, 0x08, 0x14, 0x22, 0x41],
    "L": [0x7F, 0x40, 0x40, 0x40, 0x40],
    "N": [0x7F, 0x02, 0x04, 0x08, 0x7F],
    "O": [0x3E, 0x41, 0x41, 0x41, 0x3E],
    "P": [0x7F, 0x09, 0x09, 0x09, 0x06],
    "W": [0x7F, 0x20, 0x18, 0x20, 0x7F],
    "M": [0x7F, 0x06, 0x18, 0x06, 0x7F],
    "T": [0x01, 0x01, 0x7F, 0x01, 0x01],
    "U": [0x3F, 0x40, 0x40, 0x40, 0x3F],
    "V": [0x1F, 0x20, 0x40, 0x20, 0x1F],
    "4": [0x18, 0x14, 0x12, 0x7F, 0x10],
    "5": [0x4F, 0x49, 0x49, 0x49, 0x31],
    "8": [0x36, 0x49, 0x49, 0x49, 0x36],
    "I": [0x00, 0x41, 0x7F, 0x41, 0x00],
    "R": [0x7F, 0x09, 0x19, 0x29, 0x46],
    "S": [0x46, 0x49, 0x49, 0x49, 0x31],
    "p": [0x00, 0x7E, 0x09, 0x09, 0x06],
    "i": [0x00, 0x00, 0x5F, 0x00, 0x00],
    "-": [0x08, 0x08, 0x08, 0x08, 0x08],
    ":": [0x00, 0x36, 0x36, 0x00, 0x00],
    ".": [0x00, 0x60, 0x60, 0x00, 0x00],
    "%": [0x62, 0x64, 0x08, 0x13, 0x23],
    "0": [0x3E, 0x45, 0x49, 0x51, 0x3E],
    "1": [0x00, 0x42, 0x7F, 0x40, 0x00],
    "2": [0x62, 0x51, 0x49, 0x49, 0x46],
    "3": [0x22, 0x41, 0x49, 0x49, 0x36],
    "6": [0x3C, 0x4A, 0x49, 0x49, 0x30],
    "7": [0x01, 0x71, 0x09, 0x05, 0x03],
    "9": [0x06, 0x49, 0x49, 0x29, 0x1E],
}


def draw_text(fb: Framebuffer, x: int, y: int, text: str) -> None:
    # y is top pixel.
    cx = x
    for ch in text:
        glyph = _GLYPH.get(ch)
        if glyph is None:
            glyph = _GLYPH[" "]
        for col in glyph:
            for bit in range(7):
                on = (col >> bit) & 1
                fb.set_pixel(cx, y + bit, bool(on))
            cx += 1
        # 1px spacing
        cx += 1


def draw_text_scaled(fb: Framebuffer, x: int, y: int, text: str, *, scale: int = 2, bold: bool = False) -> None:
    """Scale draw_text by nearest-neighbor pixel replication."""
    if scale <= 0:
        return
    cx = x
    for ch in text:
        glyph = _GLYPH.get(ch) or _GLYPH[" "]
        for col in glyph:
            for bit in range(7):
                if ((col >> bit) & 1) == 0:
                    continue
                px = cx
                py = y + bit
                x0 = x + (px - x) * scale
                y0 = y + (py - y) * scale
                for sy in range(scale):
                    for sx in range(scale):
                        fb.set_pixel(x0 + sx, y0 + sy, True)
                        if bold:
                            fb.set_pixel(x0 + sx + 1, y0 + sy, True)
            cx += 1
        cx += 1  # 1px spacing at glyph scale
