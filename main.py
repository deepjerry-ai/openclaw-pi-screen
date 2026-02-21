#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import time
import threading
from typing import Iterable

from openclaw_pi_screen.framebuffer import Framebuffer, draw_text
from openclaw_pi_screen.boot_animation import boot_demo, nokia_handshake_demo
from openclaw_pi_screen.pcd8544 import PCD8544, PCD8544Pins, PCD8544SPI, PCD8544SPIPins
from openclaw_pi_screen.system_stats import cpu_percent_from_proc_stat, mem_percent_from_meminfo
from openclaw_pi_screen.pil_render import pil_available, render_text_rows
from openclaw_pi_screen.openclaw_status import format_tokens_short
from openclaw_pi_screen.openclaw_state import read_openclaw_state
from openclaw_pi_screen.openclaw_version import (
    detect_openclaw_bin,
    detect_openclaw_version,
    fingerprint_path,
    read_cached_version,
    write_cached_version,
)
from openclaw_pi_screen.status_text import format_cpu_mem, format_tok_rem, lcd_sanitize, marquee


# Status UI layout (84x48, 5x7 font).
STATUS_DRAW_BORDER = False
STATUS_LINE_YS = [0, 8, 16, 24, 32, 40]  # 6 lines, last line fits (7px tall glyphs)
STATUS_X = 0
STATUS_MAX_CHARS = 14  # 84px / (5px glyph + 1px spacing)


def _lcd_ver(text: str) -> str:
    # Keep only characters our 5x7 font can render nicely for version strings.
    keep = set("0123456789.-")
    out = "".join(ch for ch in (text or "") if ch in keep)
    return out or "--"


def _best_effort_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 53))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "0.0.0.0"


def _short_ip(ip: str) -> str:
    parts = ip.split(".")
    if len(parts) == 4:
        return f"{parts[2]}.{parts[3]}"
    return ip


def _read_text(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return None


def _read_token_total(path: str) -> int | None:
    """
    OpenClaw Token consumption is app-defined.
    We read a single integer from a file (first parseable int wins).
    """
    txt = _read_text(path)
    if not txt:
        return None
    for part in txt.replace(",", " ").split():
        try:
            return int(part)
        except Exception:
            continue
    return None


def _fetch_openclaw_status() -> dict | None:
    try:
        cp = subprocess.run(
            ["openclaw", "status", "--json"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3.0,
        )
        if cp.returncode != 0:
            return None
        return json.loads(cp.stdout)
    except Exception:
        return None


def _run_text(cmd: list[str], *, timeout: float = 1.0) -> str | None:
    try:
        cp = subprocess.run(
            cmd,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=timeout,
        )
        out = (cp.stdout or "").strip()
        return out if out else None
    except Exception:
        return None


def _wlan0_ipv4() -> str | None:
    # Prefer explicit wlan0 addr over the UDP "best effort" trick.
    out = _run_text(["ip", "-4", "-o", "addr", "show", "dev", "wlan0"], timeout=0.8)
    if not out:
        return None
    # Example: "3: wlan0    inet 192.168.3.123/24 brd ... scope global dynamic ..."
    parts = out.split()
    for i, p in enumerate(parts):
        if p == "inet" and i + 1 < len(parts):
            return parts[i + 1].split("/")[0]
    return None


def _wifi_ssid() -> str | None:
    # iwgetid is the simplest when available.
    ssid = _run_text(["iwgetid", "-r"], timeout=0.8)
    if ssid:
        return ssid
    out = _run_text(["iw", "dev", "wlan0", "link"], timeout=0.8)
    if not out:
        return None
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("SSID:"):
            return line.split(":", 1)[1].strip() or None
    return None


def _contains_any(haystack: str, needles: Iterable[str]) -> bool:
    h = (haystack or "").lower()
    return any(n.lower() in h for n in needles)


def _wifi_diag_message() -> tuple[str, str]:
    """
    Return (ascii_msg, zh_msg). Use zh_msg only when PIL is available.
    Best-effort: avoid heavy calls unless we are offline (no IP).
    """
    ssid = _wifi_ssid() or "?"
    oper = _run_text(["cat", "/sys/class/net/wlan0/operstate"], timeout=0.4) or ""
    oper = oper.strip().lower()

    # Default: connecting (common during boot).
    ascii_msg = f"WIFI CONNECT {ssid}"
    zh_msg = f"WIFI CONNECTING {ssid}.."

    if oper in {"down", "dormant"}:
        ascii_msg = "WIFI DOWN"
        zh_msg = "WIFI DISABLED"
        return ascii_msg, zh_msg

    if oper not in {"up", "unknown"}:
        # Unknown/other states, keep connecting.
        return ascii_msg, zh_msg

    # Try to spot common failure modes from logs (best-effort; may be permission-limited).
    logs = _run_text(
        ["journalctl", "-b", "--no-pager", "-n", "160", "-u", "wpa_supplicant@wlan0.service"],
        timeout=1.2,
    )
    if not logs:
        logs = _run_text(["journalctl", "-b", "--no-pager", "-n", "220", "-u", "NetworkManager.service"], timeout=1.2)

    if logs:
        if _contains_any(
            logs,
            [
                "pre-shared key may be incorrect",
                "4-way handshake failed",
                "authentication failed",
                "wrong key",
                "invalid key",
                "handshake failed",
            ],
        ):
            return (f"WIFI AUTH FAIL {ssid}", f"WIFI AUTH FAIL {ssid}")
        if _contains_any(logs, ["no network found", "ssid not found", "not found", "scan failed"]):
            return (f"WIFI NO AP {ssid}", f"WIFI NO AP {ssid}")
        if _contains_any(logs, ["association rejected", "disconnected", "deauth", "reason=2", "reason=3"]):
            return (f"WIFI DISCON {ssid}", f"WIFI UNSTABLE {ssid}")

    # If we have a default route but still no IP, it may be DHCP pending.
    route = _run_text(["ip", "route", "show", "default"], timeout=0.6)
    if route:
        return (f"WIFI DHCP {ssid}", f"WIFI DHCP SECURING {ssid}..")

    return ascii_msg, zh_msg


def _status_loop(
    lcd: PCD8544,
    *,
    token_file: str,
    interval_s: float = 1.0,
    ver: str = "--",
    mod_override: str | None = None,
    font_path: str = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    font_size: int = 8,
    oc_source: str = "files",
    oc_sessions_path: str = "~/.openclaw/agents/main/sessions/sessions.json",
    oc_config_path: str = "~/.openclaw/openclaw.json",
) -> None:
    fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)
    prev_stat = _read_text("/proc/stat") or ""
    oc_state = None
    next_oc_poll = 0.0
    ip = _best_effort_ip()
    next_ip_poll = 0.0
    marquee_off = 0
    wifi_ascii = None
    wifi_zh = None
    next_wifi_poll = 0.0
    # OpenClaw CLI version is low-frequency and can be slow (Node cold start).
    # We keep the UI responsive by fetching it asynchronously, then only
    # re-running `openclaw --version` when the installed binary changes.
    cache_path = "/var/tmp/openclaw_version.txt"
    oc_ver = ver or (read_cached_version(cache_path) or "--")
    oc_ver_lock = threading.Lock()
    oc_bin = detect_openclaw_bin()
    oc_fp = fingerprint_path(os.path.expanduser(oc_bin)) if oc_bin and oc_bin != "openclaw" else None
    stop_event = threading.Event()
    # Single-page status: maximize information density on 84x48.

    def _set_ver(v: str) -> None:
        nonlocal oc_ver
        with oc_ver_lock:
            oc_ver = v or "--"

    def _get_ver() -> str:
        with oc_ver_lock:
            return oc_ver

    def _ver_worker() -> None:
        nonlocal oc_fp, oc_bin
        # First: if we don't have a version yet, try to fetch it once.
        if _get_ver() in {"--", ""} and oc_bin:
            v0 = detect_openclaw_version(timeout_s=25.0)  # slow but rare
            if v0:
                _set_ver(v0)
                write_cached_version(cache_path, v0)

        # Then: poll for installation changes and refresh only when changed.
        while not stop_event.is_set():
            time.sleep(15.0)  # cheap polling
            if not oc_bin or oc_bin == "openclaw":
                continue
            fp2 = fingerprint_path(os.path.expanduser(oc_bin))
            if fp2 is None:
                continue
            if oc_fp is None:
                oc_fp = fp2
                continue
            if fp2 != oc_fp:
                oc_fp = fp2
                v2 = detect_openclaw_version(timeout_s=25.0)
                if v2:
                    _set_ver(v2)
                    write_cached_version(cache_path, v2)

    # If the caller explicitly provided `ver`, don't override it.
    if ver is None and oc_bin:
        t = threading.Thread(target=_ver_worker, name="openclaw-version", daemon=True)
        t.start()

    def _draw_segment_bar(y: int, *, label: str, pct_used: int | None) -> None:
        """
        Draw a hollow/solid segmented bar with a label at left and percent at right.
        Fits in one 8px text line (glyph height is 7px).
        """
        draw_text(fb, 0, y, label)

        # Fixed 4-char percent field so bar width stays constant:
        # "00%".."99%" or "100%"; unknown -> " --%".
        if pct_used is None:
            pct_s = " --%"
        else:
            v = max(0, min(100, int(pct_used)))
            pct_s = "100%" if v == 100 else f"{v:02d}%"
        pct_x = PCD8544.WIDTH - (len(pct_s) * 6)  # 6px per char (5 + 1 spacing)
        draw_text(fb, pct_x, y, pct_s)

        bar_x0 = len(label) * 6  # each char consumes 6px including spacing
        bar_x1 = pct_x - 2
        bar_w = bar_x1 - bar_x0 + 1
        if bar_w < 8:
            return

        seg_w = 6
        gap = 1
        segs = max(1, bar_w // (seg_w + gap))
        total_w = segs * seg_w + (segs - 1) * gap
        start_x = bar_x0 + max(0, (bar_w - total_w) // 2)

        pu = 0.0 if pct_used is None else float(max(0, min(100, int(pct_used))))
        fill_f = (pu / 100.0) * segs
        full = int(fill_f)
        frac = fill_f - full

        y0 = y
        y1 = y + 6
        for i in range(segs):
            x0 = start_x + i * (seg_w + gap)
            x1 = x0 + seg_w - 1
            # Hollow segment (outline)
            fb.rect(x0, y0, x1, y1, True)
            # Solid fill for used portion.
            if i < full:
                fb.fill_rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, True)
            elif i == full and frac > 0.01:
                inner_w = max(1, int(round(frac * max(1, seg_w - 2))))
                fb.fill_rect(x0 + 1, y0 + 1, x0 + inner_w, y1 - 1, True)

    while True:
        now = time.time()

        # Poll OpenClaw status slower than screen refresh.
        if now >= next_oc_poll:
            if oc_source == "cmd":
                # Legacy: can be heavy on Pi (node spin-up). Kept for debugging only.
                oc_status = _fetch_openclaw_status()
                if isinstance(oc_status, dict):
                    # Convert the old JSON schema into our file-based struct (best-effort).
                    # If JSON doesn't have the fields, we'll fall back to CPU/MEM only.
                    try:
                        from openclaw_pi_screen.openclaw_status import parse_openclaw_status_json  # local import

                        oc_parsed = parse_openclaw_status_json(oc_status)
                        oc_state = type("S", (), {})()
                        oc_state.model = oc_parsed.model
                        oc_state.total_tokens = oc_parsed.total_tokens
                        oc_state.remaining_tokens = oc_parsed.remaining_tokens
                        oc_state.percent_used = oc_parsed.percent_used
                        oc_state.sessions_count = None
                        oc_state.channel_code = oc_parsed.channel_code
                        oc_state.channel_state = oc_parsed.channel_state
                        oc_state.channel_text = oc_parsed.channel_text
                    except Exception:
                        oc_state = None
                else:
                    oc_state = None
            else:
                oc_state = read_openclaw_state(sessions_path=oc_sessions_path, config_path=oc_config_path)
            next_oc_poll = now + 2.0

        if now >= next_ip_poll:
            # Prefer wlan0 IP when present (more actionable during WiFi issues).
            ip = _wlan0_ipv4() or _best_effort_ip()
            next_ip_poll = now + 5.0

        offline = (ip == "0.0.0.0")
        if offline and now >= next_wifi_poll:
            wifi_ascii, wifi_zh = _wifi_diag_message()
            next_wifi_poll = now + 4.0
        elif not offline:
            wifi_ascii, wifi_zh = None, None

        time.sleep(max(0.1, interval_s))
        curr_stat = _read_text("/proc/stat") or prev_stat
        cpu = cpu_percent_from_proc_stat(prev_stat, curr_stat)
        prev_stat = curr_stat

        meminfo = _read_text("/proc/meminfo") or ""
        mem = mem_percent_from_meminfo(meminfo)

        tok = _read_token_total(token_file)

        fb.clear()

        # Layout requested (84x48):
        # - V:<ver>
        # - M:<model>
        # - T: segmented bar (hollow/solid) + percent
        # - CPU/MEM as two segmented bars: top=CPU ("C"), bottom=MEM ("M")
        # - last line: Channel marquee (can include IP etc.)
        x = STATUS_X
        y0, y1, y2, y3, y4, y5 = STATUS_LINE_YS

        model = "unknown"
        tot = None
        rem = None
        pct = None
        ch = "CH"
        st = "UNK"
        ch_text = "unknown"
        sess_n = None
        if oc_state is not None:
            model = getattr(oc_state, "model", model) or model
            tot = getattr(oc_state, "total_tokens", tot)
            rem = getattr(oc_state, "remaining_tokens", rem)
            pct = getattr(oc_state, "percent_used", pct)
            ch = getattr(oc_state, "channel_code", ch) or ch
            st = getattr(oc_state, "channel_state", st) or st
            ch_text = getattr(oc_state, "channel_text", ch_text) or ch_text
            sess_n = getattr(oc_state, "sessions_count", sess_n)

        # Keep each line <= 14 chars.
        ver_line = f"V:{_lcd_ver(_get_ver())}"[:STATUS_MAX_CHARS]
        mod_val = lcd_sanitize(mod_override or model)
        mod_line = f"M:{mod_val}".replace("  ", " ")[:STATUS_MAX_CHARS]

        # Last line: scrolling message area (include IP + session count, etc.)
        msg_parts: list[str] = [f"IP:{ip}", f"{ch}:{st}"]
        if sess_n is not None:
            msg_parts.append(f"SESSION {sess_n}")
        msg_parts.append(ch_text)
        ch_stream = " - ".join([p for p in msg_parts if p]).strip()

        # Keep scroll readable even with a 1s refresh: move ~5 chars/sec at 1s.
        step = max(1, int(round(interval_s / 0.2)))
        marquee_off += step
        ch_line = marquee(ch_stream, width=STATUS_MAX_CHARS, offset=marquee_off)

        # If we're offline, replace the last line with WiFi diagnostics (more useful than channel).
        if offline and (wifi_ascii or wifi_zh):
            if pil_available() and wifi_zh and font_path and os.path.exists(font_path):
                # We'll render zh_msg directly (no sanitize) via PIL on the last line.
                ch_line = wifi_zh
            else:
                ch_line = marquee(lcd_sanitize(wifi_ascii or "WIFI"), width=STATUS_MAX_CHARS, offset=marquee_off)

        draw_text(fb, x, y0, ver_line)
        draw_text(fb, x, y1, mod_line)
        _draw_segment_bar(y2, label="T:", pct_used=pct)
        _draw_segment_bar(y3, label="C:", pct_used=int(round(cpu)))
        _draw_segment_bar(y4, label="M:", pct_used=int(round(mem)))
        # Channel line needs full ASCII; prefer PIL rendering if available on Pi.
        if pil_available() and font_path and os.path.exists(font_path):
            rendered = render_text_rows(
                ch_line,
                width=PCD8544.WIDTH,
                height=8,
                font_path=font_path,
                font_size=font_size,
                x=0,
                y=-1,
            )
            fb.blit_rows(rendered.width, rendered.height, rendered.rows, x, y5)
        else:
            draw_text(
                fb,
                x,
                y5,
                marquee(lcd_sanitize(ch_line), width=STATUS_MAX_CHARS, offset=marquee_off),
            )

        lcd.display(fb.buf)


def _handshake_demo(lcd: PCD8544) -> None:
    # Backwards-compatible wrapper: keep old demo name but share code with boot flow.
    nokia_handshake_demo(lcd)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sclk", type=int, default=17)
    ap.add_argument("--din", type=int, default=18)
    ap.add_argument("--dc", type=int, default=27)
    ap.add_argument("--ce", type=int, default=22)
    ap.add_argument("--rst", type=int, default=23)
    ap.add_argument("--bl", type=int, default=4)

    ap.add_argument("--contrast", type=lambda s: int(s, 0), default=0xB1)
    ap.add_argument("--no-backlight", action="store_true")
    ap.add_argument("--demo", choices=["checker", "text", "handshake", "boot", "status"], default="text")
 
    ap.add_argument("--spi-bus", type=int, default=0)
    ap.add_argument("--spi-device", type=int, default=0)
    ap.add_argument("--spi-hz", type=int, default=4_000_000)
    ap.add_argument("--token-file", default="~/.openclaw/tokens.txt")
    ap.add_argument("--status-interval", type=float, default=1.0)
    ap.add_argument("--ver", default=None)
    ap.add_argument("--mod", default=None)
    ap.add_argument("--font-path", default="/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")
    ap.add_argument("--font-size", type=int, default=8)
    ap.add_argument("--oc-source", choices=["files", "cmd"], default="files")
    ap.add_argument("--oc-sessions-path", default="~/.openclaw/agents/main/sessions/sessions.json")
    ap.add_argument("--oc-config-path", default="~/.openclaw/openclaw.json")

    args = ap.parse_args()
 
    bl_pin = None if args.no_backlight else args.bl
    # If provided, `--ver` overrides what we show. Otherwise the status loop
    # will fetch the installed OpenClaw CLI version asynchronously.
    ver = args.ver
 
    def _try_spi_or_die() -> PCD8544SPI:
        # Fast availability check: device node + module.
        dev = f"/dev/spidev{args.spi_bus}.{args.spi_device}"
        if not os.path.exists(dev):
            raise RuntimeError(f"Missing SPI device node: {dev}")
        try:
            __import__("spidev")
        except Exception as e:
            raise RuntimeError("Python module 'spidev' not available (install python3-spidev).") from e
        try:
            return PCD8544SPI(
                PCD8544SPIPins(dc=args.dc, rst=args.rst, bl=bl_pin),
                spi_bus=args.spi_bus,
                spi_device=args.spi_device,
                spi_hz=args.spi_hz,
                contrast=args.contrast,
            )
        except Exception as e:
            raise RuntimeError(f"PCD8544SPI init failed: {e!r}") from e
 
    try:
        lcd = _try_spi_or_die()
    except Exception as e:
        raise SystemExit(
            "SPI init failed. "
            "Check: dtparam=spi=on, wiring to SPI0, and user permissions on /dev/spidev*.\n"
            f"Detail: {e}"
        )
    try:
        lcd.backlight(True)
        lcd.clear()

        if args.demo == "checker":
            fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)
            fb.fill_checker(block=4)
            lcd.display(fb.buf)
            time.sleep(2.0)
            return 0

        if args.demo == "handshake":
            _handshake_demo(lcd)
            _status_loop(
                lcd,
                token_file=args.token_file,
                interval_s=args.status_interval,
                ver=ver,
                mod_override=args.mod,
                font_path=args.font_path,
                font_size=args.font_size,
                oc_source=args.oc_source,
                oc_sessions_path=args.oc_sessions_path,
                oc_config_path=args.oc_config_path,
            )
            return 0

        if args.demo == "boot":
            boot_demo(lcd)
            _status_loop(
                lcd,
                token_file=args.token_file,
                interval_s=args.status_interval,
                ver=ver,
                mod_override=args.mod,
                font_path=args.font_path,
                font_size=args.font_size,
                oc_source=args.oc_source,
                oc_sessions_path=args.oc_sessions_path,
                oc_config_path=args.oc_config_path,
            )
            return 0

        if args.demo == "status":
            _status_loop(
                lcd,
                token_file=args.token_file,
                interval_s=args.status_interval,
                ver=ver,
                mod_override=args.mod,
                font_path=args.font_path,
                font_size=args.font_size,
                oc_source=args.oc_source,
                oc_sessions_path=args.oc_sessions_path,
                oc_config_path=args.oc_config_path,
            )
            return 0

        fb = Framebuffer(PCD8544.WIDTH, PCD8544.HEIGHT)
        fb.clear()
        fb.rect(0, 0, PCD8544.WIDTH - 1, PCD8544.HEIGHT - 1, True)

        draw_text(fb, 6, 6, "OPENCLAW")
        draw_text(fb, 6, 18, "PCD8544 OK")
        draw_text(fb, 6, 30, f"ip:{_best_effort_ip()}")

        lcd.display(fb.buf)
        time.sleep(5.0)

        # quick animation to verify updates
        for x in range(0, PCD8544.WIDTH, 4):
            fb.clear()
            fb.rect(0, 0, PCD8544.WIDTH - 1, PCD8544.HEIGHT - 1, True)
            draw_text(fb, 6, 6, "OPENCLAW")
            fb.rect(2 + x, 42, 2 + x + 6, 46, True)
            lcd.display(fb.buf)
            time.sleep(0.05)

        return 0
    finally:
        lcd.close()


if __name__ == "__main__":
    raise SystemExit(main())
