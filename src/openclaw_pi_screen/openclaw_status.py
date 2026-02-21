#!/usr/bin/env python3

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OpenClawStatus:
    channel_code: str  # e.g. TG
    channel_state: str  # e.g. OK/CFG/UNK
    channel_text: str  # full channel summary text (for marquee)
    model: str
    total_tokens: int | None
    remaining_tokens: int | None
    percent_used: int | None


def format_tokens_short(n: int | None) -> str:
    if n is None:
        return "----"
    if n < 1000:
        return str(n)
    k = n // 1000
    # Use uppercase K so it renders on the built-in font.
    return f"{k}K"


def _channel_from_summary(lines: list[str]) -> tuple[str, str]:
    txt = "\n".join(lines).lower()
    if "telegram" in txt:
        code = "TG"
    elif "whatsapp" in txt:
        code = "WA"
    elif "discord" in txt:
        code = "DC"
    elif "slack" in txt:
        code = "SL"
    elif "signal" in txt:
        code = "SG"
    else:
        code = "CH"

    if " ok" in txt or txt.strip().endswith("ok"):
        state = "OK"
    elif "configured" in txt:
        state = "CFG"
    else:
        state = "UNK"

    return code, state


def parse_openclaw_status_json(obj: dict) -> OpenClawStatus:
    lines = obj.get("channelSummary") or []
    if not isinstance(lines, list):
        lines = []
    lines = [str(x) for x in lines]

    ch_code, ch_state = _channel_from_summary(lines)
    ch_text = " | ".join([x.strip() for x in lines if str(x).strip()])

    model = "unknown"
    total = None
    rem = None
    pct = None

    sessions = obj.get("sessions") or {}
    recent = sessions.get("recent") or []
    if isinstance(recent, list) and recent:
        r0 = recent[0] or {}
        if isinstance(r0, dict):
            model = str(r0.get("model") or model)
            try:
                total = int(r0.get("totalTokens")) if r0.get("totalTokens") is not None else None
            except Exception:
                total = None
            try:
                rem = int(r0.get("remainingTokens")) if r0.get("remainingTokens") is not None else None
            except Exception:
                rem = None
            try:
                pct = int(r0.get("percentUsed")) if r0.get("percentUsed") is not None else None
            except Exception:
                pct = None

    return OpenClawStatus(
        channel_code=ch_code,
        channel_state=ch_state,
        channel_text=ch_text or "unknown",
        model=model,
        total_tokens=total,
        remaining_tokens=rem,
        percent_used=pct,
    )
