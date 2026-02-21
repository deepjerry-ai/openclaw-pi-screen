#!/usr/bin/env python3

from __future__ import annotations


LCD_SAFE_CHARS = set(" ABCDEFGHIKLMNOPRSTUVW0123456789-:.%")


def lcd_sanitize(text: str) -> str:
    """
    Map dynamic strings into characters supported by our tiny 5x7 font.
    Unsupported characters become spaces.
    """
    s = (text or "").upper()
    return "".join(ch if ch in LCD_SAFE_CHARS else " " for ch in s)


def compute_bar_fill(pct: int | None, segs: int) -> tuple[int, float]:
    """
    Convert a percent (0..100) into (full_segments, fractional_next) for a segmented bar.
    """
    if segs <= 0:
        return 0, 0.0
    if pct is None:
        return 0, 0.0
    p = float(max(0, min(100, int(pct))))
    fill_f = (p / 100.0) * float(segs)
    full = int(fill_f)
    frac = fill_f - full
    if full >= segs:
        return segs, 0.0
    if full < 0:
        return 0, 0.0
    if frac < 0.0:
        frac = 0.0
    if frac > 1.0:
        frac = 1.0
    return full, frac


def marquee(text: str, *, width: int, offset: int, gap: str = "   ") -> str:
    """
    Return a fixed-width window over text that scrolls (wraps) with a gap.
    """
    if width <= 0:
        return ""
    base = (text or "").strip()
    if not base:
        return " " * width
    stream = base + gap
    n = len(stream)
    if n <= width:
        return (stream + (" " * width))[:width]
    off = offset % n
    out = (stream[off:] + stream[:off])
    return out[:width]


def format_cpu_mem(cpu: float, mem: float, *, width: int = 14) -> str:
    c = int(round(cpu))
    m = int(round(mem))
    # Prefer "CPU 10% MEM 34%". This may exceed 14 chars, so we fall back to
    # dropping the inter-group space while keeping spaces after the labels.
    s = f"CPU {c}% MEM {m}%"
    if len(s) <= width:
        return s
    s = f"CPU {c}%MEM {m}%"
    if len(s) <= width:
        return s
    # Tight form for 3-digit edge cases: "CPU100%MEM100%" (13)
    s = f"CPU{c}%MEM{m}%"
    return s[:width]


def format_tok_rem(tot: str, pct: int | None, rem: str, *, width: int = 14) -> str:
    p = "--" if pct is None else str(int(pct))
    # "TOK10k 3%R389k" fits exactly 14 in common case.
    s = f"TOK{tot} {p}%R{rem}"
    if len(s) <= width:
        return s
    # Drop space first.
    s = f"TOK{tot}{p}%R{rem}"
    if len(s) <= width:
        return s
    # Drop percent sign if still too long.
    s = f"TOK{tot}{p}R{rem}"
    if len(s) <= width:
        return s
    # Last resort: hard truncate.
    return s[:width]
