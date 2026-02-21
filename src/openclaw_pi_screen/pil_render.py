#!/usr/bin/env python3

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RenderedMono:
    width: int
    height: int
    rows: list[int]  # per-row bitmasks, LSB = leftmost


def pil_available() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except Exception:
        return False


def render_text_rows(
    text: str,
    *,
    width: int,
    height: int,
    font_path: str,
    font_size: int,
    x: int = 0,
    y: int = 0,
) -> RenderedMono:
    """
    Render UTF-8 text (Chinese included) to a 1-bit bitmap and return rows bitmasks.
    Requires Pillow on the target machine.
    """
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    img = Image.new("1", (width, height), 0)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, font_size)
    draw.text((x, y), text, font=font, fill=1)

    rows: list[int] = []
    px = img.load()
    for yy in range(height):
        mask = 0
        for xx in range(width):
            if px[xx, yy]:
                mask |= 1 << xx
        rows.append(mask)

    return RenderedMono(width=width, height=height, rows=rows)

