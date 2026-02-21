#!/usr/bin/env python3
from __future__ import annotations

import os
import time

from openclaw_pi_screen.boot_strip import load_strip_pages_from_png
from openclaw_pi_screen.framebuffer import Framebuffer, draw_text
from openclaw_pi_screen.icons import (
    LOBSTER_H,
    LOBSTER_ROWS,
    LOBSTER_W,
    PHONE_H,
    PHONE_ROWS,
    PHONE_W,
)
from openclaw_pi_screen.pcd8544 import PCD8544


# Target speed for scroll (px/sec). We adapt step size to actual refresh time
# so animation stays fast even when bit-banged SPI is the bottleneck.
# Slow down further based on user feedback (reduces ghosting).
SCROLL_PX_PER_S = 22.0
SCROLL_MAX_FPS = 18
SPLASH_PROGRESS_FPS = 8
SCROLL_MAX_STEP_PX = 1  # cap per-frame movement to reduce LCD ghosting
ANIM_CONTRAST = 0xA0  # lower than the default 0xB1; tweak for less ghosting


def _asset_path(rel: str) -> str:
    here = os.path.dirname(__file__)
    return os.path.join(here, rel)


def _cap_scroll_step(*, last_off: int, desired_off: int, max_step: int) -> int:
    """
    Limit the scroll delta per displayed frame.

    On PCD8544, large per-frame motion can look like "trailing/ghosting" because
    the LCD response is slow. Capping to 1px/frame improves perceived sharpness.
    """
    if desired_off <= last_off:
        return last_off
    step = max(1, int(max_step))
    return min(desired_off, last_off + step)


def _set_contrast_best_effort(lcd: object, contrast: int) -> None:
    """
    Best-effort runtime contrast change for PCD8544.
    Works for both GPIO and SPI backends (both expose cmd()).
    """
    cmd = getattr(lcd, "cmd", None)
    if not callable(cmd):
        return
    c = int(contrast) & 0xFF
    # Extended instruction set -> Vop -> back to basic -> normal mode.
    cmd(0x21)
    cmd(c)
    cmd(0x20)
    cmd(0x0C)


def evolution_scroll_demo(
    lcd: PCD8544,
    *,
    px_per_s: float = SCROLL_PX_PER_S,
    max_fps: int = SCROLL_MAX_FPS,
    hold_s: float = 0.05,
    anim_contrast: int | None = ANIM_CONTRAST,
) -> None:
    """
    Segment 1: show the evolution strip by scrolling an 84x48 window from left to right.
    """
    fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)
    orig_contrast = getattr(lcd, "contrast", None)
    if anim_contrast is not None and isinstance(orig_contrast, int):
        _set_contrast_best_effort(lcd, int(anim_contrast))

    try:
        try:
            strip_w, pages = load_strip_pages_from_png(_asset_path("assets/evolution.png"), target_h=48, threshold=128)
        except Exception:
            # Degrade gracefully: show a short message then return (boot continues to status).
            fb.clear()
            draw_text(fb, 0, 0, "BOOT")
            draw_text(fb, 0, 10, "NO ASSET")
            lcd.display(fb.buf)
            time.sleep(0.4)
            return

        if strip_w <= PCD8544.WIDTH:
            # Center and hold briefly.
            pad = (PCD8544.WIDTH - strip_w) // 2
            fb.clear()
            for page in range(6):
                fb.buf[page * 84 + pad : page * 84 + pad + strip_w] = pages[page][0:strip_w]
            lcd.display(fb.buf)
            time.sleep(0.35)
            return

        max_off = strip_w - PCD8544.WIDTH
        min_dt = 1.0 / max(1, max_fps)

        if px_per_s <= 0:
            # Degenerate case: show the first window and return.
            for page in range(6):
                fb.buf[page * 84 : (page + 1) * 84] = pages[page][0:84]
            lcd.display(fb.buf)
            time.sleep(0.35)
            return

        off_f = 0.0
        last_off = -1
        prev_t = time.monotonic()
        # Use last_off as the termination condition to avoid getting stuck
        # when off_f clamps at max_off (float) and off stops changing.
        while last_off < max_off:
            now = time.monotonic()
            dt = now - prev_t
            if dt < min_dt:
                time.sleep(min_dt - dt)
                now = time.monotonic()
                dt = now - prev_t
            prev_t = now

            off_f = min(float(max_off), off_f + max(0.0, px_per_s) * dt)
            desired_off = int(off_f)
            off = _cap_scroll_step(last_off=last_off, desired_off=desired_off, max_step=SCROLL_MAX_STEP_PX)
            if off == last_off:
                continue
            last_off = off
            for page in range(6):
                fb.buf[page * 84 : (page + 1) * 84] = pages[page][off : off + 84]
            lcd.display(fb.buf)
            # No extra sleep here; next loop enforces max_fps.

        time.sleep(max(0.0, hold_s))
    finally:
        if isinstance(orig_contrast, int):
            _set_contrast_best_effort(lcd, int(orig_contrast))


def splash_demo(lcd: PCD8544, *, hold_s: float = 3.0) -> None:
    """
    Segment 0: show a static splash image for a fixed duration.

    Use a pre-rendered 84x48 PNG as the background (no runtime scaling), and
    overlay a bottom "Loading" progress bar that advances with time.
    """
    base = _render_splash_base_buf(_asset_path("assets/openclaw_pi_screen2_84x48.png"))
    if base is None:
        fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)
        fb.clear()
        draw_text(fb, 0, 0, "BOOT")
        draw_text(fb, 0, 10, "NO SPLSH")
        lcd.display(fb.buf)
        time.sleep(0.35)
        return
    _show_loading_bar(lcd, base, duration_s=max(0.0, hold_s), fps=SPLASH_PROGRESS_FPS)


def _render_splash_base_buf(path_84x48_png: str) -> bytes | None:
    """
    Load a pre-rendered 84x48 PNG into PCD8544 page buffer.
    """
    try:
        strip_w, pages = load_strip_pages_from_png(path_84x48_png, target_h=48, threshold=160)
        if strip_w != PCD8544.WIDTH:
            return None
        fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)
        fb.clear()
        for page in range(6):
            fb.buf[page * 84 : (page + 1) * 84] = pages[page][0:84]
        return bytes(fb.buf)
    except Exception:
        return None


def _show_loading_bar(lcd: PCD8544, base_buf: bytes, *, duration_s: float, fps: int) -> None:
    steps = max(1, int(round(max(1.0, duration_s) * max(1, fps))))
    dt = 0.0 if steps <= 0 else (duration_s / float(steps))
    start = time.monotonic()
    for i in range(steps + 1):
        # Compute progress based on time so it looks uniform even if a frame is slow.
        t = 1.0 if duration_s <= 0 else min(1.0, (time.monotonic() - start) / duration_s)
        lcd.display(render_loading_bar_overlay(base_buf, progress=t))
        inner_w, fill_w = loading_bar_fill_width(t)
        # If the bar is visually full (rounding), exit immediately to avoid
        # "full bar but still waiting" feeling.
        if fill_w >= inner_w and inner_w > 0:
            break
        if i < steps and dt > 0:
            # Sleep relative to schedule to minimize drift.
            target = start + (i + 1) * dt
            now = time.monotonic()
            if target > now:
                time.sleep(target - now)


def render_loading_bar_overlay(base_buf: bytes, *, progress: float) -> bytes:
    """
    Overlay a 4px-tall progress bar at the bottom of the screen.
    - Outer border is 1px.
    - Inner fill area is 2px tall (the middle two pixels).
    """
    fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)
    if len(base_buf) == len(fb.buf):
        fb.buf[:] = base_buf
    else:
        fb.clear()

    # Bottom 4px band: y=44..47
    x0, x1 = 2, PCD8544.WIDTH - 3
    y0, y1 = 44, 47
    fb.rect(x0, y0, x1, y1, True)

    # Inner fill area: y=45..46, x=3..(x1-1)
    inner_x0, inner_x1 = x0 + 1, x1 - 1
    inner_y0, inner_y1 = y0 + 1, y1 - 1
    if inner_x1 >= inner_x0 and inner_y1 >= inner_y0:
        p = 0.0 if progress is None else float(progress)
        if p < 0.0:
            p = 0.0
        if p > 1.0:
            p = 1.0
        inner_w = (inner_x1 - inner_x0 + 1)
        fill_w = int(round(inner_w * p))
        if fill_w > 0:
            fb.fill_rect(inner_x0, inner_y0, inner_x0 + fill_w - 1, inner_y1, True)

    return bytes(fb.buf)


def loading_bar_fill_width(progress: float) -> tuple[int, int]:
    """
    Return (inner_width, fill_width) for the bottom loading bar, using the same
    rounding as the renderer. This is used to decide when the bar appears full.
    """
    x0, x1 = 2, PCD8544.WIDTH - 3
    inner_x0, inner_x1 = x0 + 1, x1 - 1
    inner_w = max(0, inner_x1 - inner_x0 + 1)
    p = 0.0 if progress is None else float(progress)
    if p < 0.0:
        p = 0.0
    if p > 1.0:
        p = 1.0
    fill_w = int(round(inner_w * p))
    if fill_w > inner_w:
        fill_w = inner_w
    return inner_w, fill_w

def boot_demo(lcd: PCD8544) -> None:
    splash_demo(lcd, hold_s=3.0)
    evolution_scroll_demo(lcd, px_per_s=SCROLL_PX_PER_S, max_fps=SCROLL_MAX_FPS, hold_s=0.05)
    # Note: Nokia handshake segment is kept as a standalone demo/segment,
    # but is no longer part of the default boot sequence.


def nokia_handshake_demo(lcd: PCD8544) -> None:
    """
    Segment 2: the "Nokia 5110" handshake screen (nostalgia moment).
    Kept dependency-free: uses built-in bitmap icons + 5x7 ASCII text.
    """
    fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)

    # Animation: 🦞 (left) and 📱 (right) approach, then a caption screen.
    y = 10
    left_start = -LOBSTER_W
    left_end = 20
    right_start = PCD8544.WIDTH + PHONE_W
    right_end = 44

    steps = 18
    for i in range(steps):
        t = i / (steps - 1)
        lx = int(left_start + (left_end - left_start) * t)
        rx = int(right_start + (right_end - right_start) * t)

        fb.clear()
        fb.blit_rows(LOBSTER_W, LOBSTER_H, LOBSTER_ROWS, lx, y)
        fb.blit_rows(PHONE_W, PHONE_H, PHONE_ROWS, rx, y)
        draw_text(fb, 0, 0, "OpenClaw x")
        lcd.display(fb.buf)
        time.sleep(0.045)

    # Hold meeting moment briefly.
    for _ in range(6):
        fb.clear()
        fb.blit_rows(LOBSTER_W, LOBSTER_H, LOBSTER_ROWS, left_end, y)
        fb.blit_rows(PHONE_W, PHONE_H, PHONE_ROWS, right_end, y)
        draw_text(fb, 0, 0, "Nokia 5110")
        lcd.display(fb.buf)
        time.sleep(0.06)

    # Caption (ASCII fallback on-screen; full Chinese/emoji is in README).
    fb.clear()
    draw_text(fb, 6, 10, "28Y REUNION")
    draw_text(fb, 6, 22, "OpenClaw x")
    draw_text(fb, 6, 34, "Nokia 5110")
    lcd.display(fb.buf)
    time.sleep(1.2)
