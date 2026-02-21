#!/usr/bin/env python3
"""
Convert an arbitrary PNG into a Nokia 5110 / PCD8544-friendly 84x48 monochrome PNG.

Pipeline:
- decode PNG (no Pillow)
- auto-crop whitespace
- cover-scale to 84x48
- output:
  - exact 84x48 PNG (8-bit grayscale)
  - optional x4 preview for easy viewing
"""

from __future__ import annotations

import argparse
import os
import struct
import zlib

import sys

# Allow running from repo root without installing as a package.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from openclaw_pi_screen.boot_strip import load_mono_rows_cover_from_png  # noqa: E402


def _write_png_gray(path: str, w: int, h: int, rows_bits: list[int], *, scale: int = 1) -> None:
    out_w = w * scale
    out_h = h * scale

    raw = bytearray()
    for y in range(out_h):
        raw.append(0)  # filter
        sy = y // scale
        m = rows_bits[sy]
        for x in range(out_w):
            sx = x // scale
            on = 1 if ((m >> sx) & 1) else 0
            raw.append(0 if on else 255)

    comp = zlib.compress(bytes(raw), level=9)

    def chunk(typ: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + typ
            + data
            + struct.pack("!I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        )

    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png += chunk(b"IHDR", struct.pack("!IIBBBBB", out_w, out_h, 8, 0, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="Source PNG")
    ap.add_argument("dst", help="Output 84x48 PNG path")
    ap.add_argument("--threshold", type=int, default=160)
    ap.add_argument("--no-crop", action="store_true")
    ap.add_argument("--preview-x4", action="store_true")
    args = ap.parse_args()

    w, h, rows = load_mono_rows_cover_from_png(
        args.src, target_w=84, target_h=48, threshold=args.threshold, crop=(not args.no_crop)
    )
    _write_png_gray(args.dst, w, h, rows, scale=1)

    if args.preview_x4:
        base, ext = os.path.splitext(args.dst)
        _write_png_gray(base + "_x4" + ext, w, h, rows, scale=4)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
