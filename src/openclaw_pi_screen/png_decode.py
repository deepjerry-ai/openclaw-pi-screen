#!/usr/bin/env python3
from __future__ import annotations

import struct
import zlib


def _read_exact(f, n: int) -> bytes:
    b = f.read(n)
    if len(b) != n:
        raise ValueError("truncated png")
    return b


def _paeth(a: int, b: int, c: int) -> int:
    # PNG Paeth predictor.
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter_scanlines(raw: bytes, *, w: int, h: int, bpp: int) -> bytes:
    stride = w * bpp
    out = bytearray(h * stride)
    i = 0
    prev = bytearray(stride)
    for y in range(h):
        if i >= len(raw):
            raise ValueError("truncated scanlines")
        ftype = raw[i]
        i += 1
        row = bytearray(raw[i : i + stride])
        if len(row) != stride:
            raise ValueError("truncated row")
        i += stride

        if ftype == 0:
            pass
        elif ftype == 1:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + left) & 0xFF
        elif ftype == 2:
            for x in range(stride):
                row[x] = (row[x] + prev[x]) & 0xFF
        elif ftype == 3:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                up = prev[x]
                row[x] = (row[x] + ((left + up) // 2)) & 0xFF
        elif ftype == 4:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                up = prev[x]
                up_left = prev[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + _paeth(left, up, up_left)) & 0xFF
        else:
            raise ValueError(f"unsupported filter {ftype}")

        out[y * stride : (y + 1) * stride] = row
        prev = row
    return bytes(out)


def decode_png(path: str) -> tuple[int, int, str, bytes]:
    """
    Decode a non-interlaced PNG into raw pixels.

    Supports:
      - bit depth 8
      - color type 2 (RGB), 6 (RGBA), 0 (grayscale)
      - filters 0..4
      - non-interlaced only

    Returns: (width, height, mode, raw)
      - mode: "RGB" | "RGBA" | "L"
      - raw: row-major bytes, no per-row filter byte
    """
    with open(path, "rb") as f:
        sig = _read_exact(f, 8)
        if sig != b"\x89PNG\r\n\x1a\n":
            raise ValueError("not a png")

        w = h = None  # type: ignore[assignment]
        bit_depth = None  # type: ignore[assignment]
        color_type = None  # type: ignore[assignment]
        interlace = None  # type: ignore[assignment]
        idat_parts: list[bytes] = []

        while True:
            hdr = f.read(8)
            if len(hdr) == 0:
                raise ValueError("missing IEND")
            if len(hdr) != 8:
                raise ValueError("truncated chunk header")
            length, ctype = struct.unpack(">I4s", hdr)
            data = _read_exact(f, length)
            _crc = _read_exact(f, 4)  # ignore

            if ctype == b"IHDR":
                if length != 13:
                    raise ValueError("bad IHDR")
                w, h, bit_depth, color_type, _cm, _fm, interlace = struct.unpack(">IIBBBBB", data)
                if bit_depth != 8:
                    raise ValueError("unsupported bit depth")
                if interlace != 0:
                    raise ValueError("interlaced png not supported")
            elif ctype == b"IDAT":
                idat_parts.append(data)
            elif ctype == b"IEND":
                break
            else:
                # Skip other chunks (PLTE/tEXt/etc).
                pass

        if w is None or h is None or bit_depth is None or color_type is None:
            raise ValueError("missing IHDR")

        if color_type == 2:
            mode = "RGB"
            bpp = 3
        elif color_type == 6:
            mode = "RGBA"
            bpp = 4
        elif color_type == 0:
            mode = "L"
            bpp = 1
        else:
            raise ValueError("unsupported color type")

        comp = b"".join(idat_parts)
        decomp = zlib.decompress(comp)
        raw = _unfilter_scanlines(decomp, w=w, h=h, bpp=bpp)
        return int(w), int(h), mode, raw

