#!/usr/bin/env python3

from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class OpenClawState:
    model: str
    context_tokens: int | None
    total_tokens: int | None
    remaining_tokens: int | None
    percent_used: int | None
    sessions_count: int | None
    channel_code: str  # e.g. TG
    channel_state: str  # e.g. ON/CFG/UNK
    channel_text: str  # full channel summary text (for marquee)


def _read_json(path: str) -> dict | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _pick_primary_session(sessions: dict) -> dict | None:
    """
    sessions.json is a dict keyed by session id, with per-session dict values.
    Prefer the most recently updated session; fall back to max totalTokens.
    """
    best = None
    for _k, v in sessions.items():
        if not isinstance(v, dict):
            continue
        updated = v.get("updatedAt")
        total = v.get("totalTokens")
        try:
            updated_i = int(updated) if updated is not None else -1
        except Exception:
            updated_i = -1
        try:
            total_i = int(total) if total is not None else -1
        except Exception:
            total_i = -1
        score = (updated_i, total_i)
        if best is None or score > best[0]:
            best = (score, v)
    return best[1] if best else None


def _channels_summary(openclaw_obj: dict | None) -> tuple[str, str, str]:
    """
    Return (code, state, text) for enabled channels based on ~/.openclaw/openclaw.json.
    """
    if not openclaw_obj:
        return ("CH", "UNK", "channels unknown")

    ch = openclaw_obj.get("channels") or {}
    if not isinstance(ch, dict):
        return ("CH", "UNK", "channels unknown")

    enabled: list[str] = []
    if isinstance(ch.get("telegram"), dict) and ch["telegram"].get("enabled") is True:
        enabled.append("Telegram")
    if isinstance(ch.get("whatsapp"), dict) and ch["whatsapp"].get("enabled") is True:
        enabled.append("WhatsApp")
    if isinstance(ch.get("discord"), dict) and ch["discord"].get("enabled") is True:
        enabled.append("Discord")
    if isinstance(ch.get("slack"), dict) and ch["slack"].get("enabled") is True:
        enabled.append("Slack")
    if isinstance(ch.get("signal"), dict) and ch["signal"].get("enabled") is True:
        enabled.append("Signal")

    if not enabled:
        return ("CH", "OFF", "no channels enabled")

    txt = " | ".join([f"{n}: ON" for n in enabled])
    # pick a short code for the first enabled channel
    first = enabled[0].lower()
    if first.startswith("telegram"):
        return ("TG", "ON", txt)
    if first.startswith("whatsapp"):
        return ("WA", "ON", txt)
    if first.startswith("discord"):
        return ("DC", "ON", txt)
    if first.startswith("slack"):
        return ("SL", "ON", txt)
    if first.startswith("signal"):
        return ("SG", "ON", txt)
    return ("CH", "ON", txt)


def read_openclaw_state(
    *,
    sessions_path: str = "~/.openclaw/agents/main/sessions/sessions.json",
    config_path: str = "~/.openclaw/openclaw.json",
) -> OpenClawState | None:
    sp = os.path.expanduser(sessions_path)
    cp = os.path.expanduser(config_path)

    sessions = _read_json(sp)
    if sessions is None:
        return None

    sess0 = _pick_primary_session(sessions) or {}
    model = str(sess0.get("model") or "unknown")

    def _int_or_none(x) -> int | None:
        try:
            return int(x) if x is not None else None
        except Exception:
            return None

    total = _int_or_none(sess0.get("totalTokens"))
    ctx = _int_or_none(sess0.get("contextTokens"))
    pct = (total * 100 // ctx) if (total is not None and ctx) else None
    rem = (ctx - total) if (total is not None and ctx) else None

    oc = _read_json(cp)
    ch_code, ch_state, ch_text = _channels_summary(oc)

    return OpenClawState(
        model=model,
        context_tokens=ctx,
        total_tokens=total,
        remaining_tokens=rem,
        percent_used=pct,
        sessions_count=len(sessions),
        channel_code=ch_code,
        channel_state=ch_state,
        channel_text=ch_text,
    )
