#!/usr/bin/env python3
from __future__ import annotations

from openclaw_pi_screen.png_decode import decode_png


def _round_div(n: int, d: int) -> int:
    return (n + (d // 2)) // d


def _get_rgb(raw: bytes, *, mode: str, w: int, x: int, y: int) -> tuple[int, int, int, int]:
    """
    Return (r,g,b,a) at (x,y). a is 255 for non-alpha modes.
    """
    if mode == "RGB":
        i = (y * w + x) * 3
        return raw[i], raw[i + 1], raw[i + 2], 255
    if mode == "RGBA":
        i = (y * w + x) * 4
        return raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
    # L
    i = (y * w + x)
    v = raw[i]
    return v, v, v, 255


def _is_on(r: int, g: int, b: int, a: int, threshold: int) -> bool:
    if a == 0:
        return False
    luma = (299 * r + 587 * g + 114 * b) // 1000
    return luma < threshold


def _find_bbox(
    src_w: int, src_h: int, mode: str, raw: bytes, *, threshold: int, margin: int = 2
) -> tuple[int, int, int, int]:
    """
    Return (x0,y0,x1,y1) inclusive bounding box for "on" pixels.
    If none found, return full image bounds.
    """
    x0 = src_w
    y0 = src_h
    x1 = -1
    y1 = -1
    for y in range(src_h):
        for x in range(src_w):
            r, g, b, a = _get_rgb(raw, mode=mode, w=src_w, x=x, y=y)
            if _is_on(r, g, b, a, threshold):
                if x < x0:
                    x0 = x
                if y < y0:
                    y0 = y
                if x > x1:
                    x1 = x
                if y > y1:
                    y1 = y

    if x1 < x0 or y1 < y0:
        return (0, 0, src_w - 1, src_h - 1)

    x0 = max(0, x0 - margin)
    y0 = max(0, y0 - margin)
    x1 = min(src_w - 1, x1 + margin)
    y1 = min(src_h - 1, y1 + margin)
    return (x0, y0, x1, y1)


def load_mono_rows_fit_from_png(
    path: str,
    *,
    max_w: int,
    max_h: int,
    threshold: int = 128,
    crop: bool = True,
) -> tuple[int, int, list[int]]:
    """
    Load a PNG, optionally auto-crop whitespace, then scale (nearest-neighbor) to fit
    within max_w x max_h. Returns (w,h,rows) where rows are per-row bitmasks
    (LSB = leftmost). Intended for static splash composition.
    """
    src_w, src_h, mode, raw = decode_png(path)
    if max_w <= 0 or max_h <= 0:
        raise ValueError("max_w/max_h must be > 0")
    if threshold < 0 or threshold > 255:
        raise ValueError("threshold out of range")

    if crop:
        bx0, by0, bx1, by1 = _find_bbox(src_w, src_h, mode, raw, threshold=threshold, margin=2)
    else:
        bx0, by0, bx1, by1 = (0, 0, src_w - 1, src_h - 1)

    crop_w = max(1, (bx1 - bx0 + 1))
    crop_h = max(1, (by1 - by0 + 1))

    # Fit while preserving aspect ratio (nearest-neighbor).
    # Choose the limiting dimension using pure integer comparisons:
    # scale = min(max_w/crop_w, max_h/crop_h).
    if (max_w * crop_h) <= (max_h * crop_w):
        # width-limited
        new_w = max_w
        new_h = max(1, min(max_h, _round_div(crop_h * max_w, crop_w)))
    else:
        # height-limited
        new_h = max_h
        new_w = max(1, min(max_w, _round_div(crop_w * max_h, crop_h)))

    rows: list[int] = [0] * new_h
    for y in range(new_h):
        sy = by0 + (y * crop_h) // new_h
        mask = 0
        for x in range(new_w):
            sx = bx0 + (x * crop_w) // new_w
            r, g, b, a = _get_rgb(raw, mode=mode, w=src_w, x=sx, y=sy)
            if _is_on(r, g, b, a, threshold):
                mask |= 1 << x
        rows[y] = mask

    return new_w, new_h, rows


def load_mono_rows_cover_from_png(
    path: str,
    *,
    target_w: int,
    target_h: int,
    threshold: int = 128,
    crop: bool = True,
) -> tuple[int, int, list[int]]:
    """
    Load a PNG, optionally auto-crop whitespace, then scale (nearest-neighbor) to
    *cover* target_w x target_h and center-crop to exactly that size.

    This is ideal for a splash screen because it produces a full-frame 84x48
    composition without requiring manual PNG layout tweaks.
    """
    src_w, src_h, mode, raw = decode_png(path)
    if target_w <= 0 or target_h <= 0:
        raise ValueError("target_w/target_h must be > 0")
    if threshold < 0 or threshold > 255:
        raise ValueError("threshold out of range")

    if crop:
        bx0, by0, bx1, by1 = _find_bbox(src_w, src_h, mode, raw, threshold=threshold, margin=2)
    else:
        bx0, by0, bx1, by1 = (0, 0, src_w - 1, src_h - 1)

    crop_w = max(1, (bx1 - bx0 + 1))
    crop_h = max(1, (by1 - by0 + 1))

    # Cover while preserving aspect ratio:
    # scale = max(target_w/crop_w, target_h/crop_h)
    if (target_w * crop_h) >= (target_h * crop_w):
        # width-driven scaling
        scaled_w = target_w
        scaled_h = max(1, _round_div(crop_h * target_w, crop_w))
    else:
        # height-driven scaling
        scaled_h = target_h
        scaled_w = max(1, _round_div(crop_w * target_h, crop_h))

    # Center crop offsets in scaled space.
    x_off = max(0, (scaled_w - target_w) // 2)
    y_off = max(0, (scaled_h - target_h) // 2)

    rows: list[int] = [0] * target_h
    for y in range(target_h):
        ys = y + y_off
        sy = by0 + (ys * crop_h) // scaled_h
        mask = 0
        for x in range(target_w):
            xs = x + x_off
            sx = bx0 + (xs * crop_w) // scaled_w
            r, g, b, a = _get_rgb(raw, mode=mode, w=src_w, x=sx, y=sy)
            if _is_on(r, g, b, a, threshold):
                mask |= 1 << x
        rows[y] = mask

    return target_w, target_h, rows


def load_strip_pages_from_png(path: str, *, target_h: int = 48, threshold: int = 128) -> tuple[int, list[bytearray]]:
    """
    Load a PNG and convert it into a horizontally scrollable 1-bit strip encoded
    in PCD8544 page format (6 pages x strip_w bytes).
    """
    src_w, src_h, mode, raw = decode_png(path)
    if target_h <= 0:
        raise ValueError("target_h must be > 0")
    if threshold < 0 or threshold > 255:
        raise ValueError("threshold out of range")

    # Scale to target_h with nearest-neighbor.
    strip_w = _round_div(src_w * target_h, src_h)
    if strip_w <= 0:
        strip_w = 1

    pages = [bytearray(strip_w) for _ in range(6)]

    for y in range(target_h):
        sy = (y * src_h) // target_h
        page = y // 8
        bit = y % 8
        mask = 1 << bit
        row_base = page  # just for clarity
        for x in range(strip_w):
            sx = (x * src_w) // strip_w
            r, g, b, a = _get_rgb(raw, mode=mode, w=src_w, x=sx, y=sy)
            if _is_on(r, g, b, a, threshold):
                pages[row_base][x] |= mask

    return strip_w, pages
