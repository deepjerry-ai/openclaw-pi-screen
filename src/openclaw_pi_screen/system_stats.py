#!/usr/bin/env python3

from __future__ import annotations


def _parse_cpu_line(proc_stat: str) -> tuple[int, int]:
    """
    Return (total, idle) jiffies from a /proc/stat snapshot.
    Format: cpu  user nice system idle iowait irq softirq steal guest guest_nice
    """
    for line in proc_stat.splitlines():
        if line.startswith("cpu "):
            parts = line.split()
            nums = [int(x) for x in parts[1:]]
            total = sum(nums)
            idle = nums[3] + (nums[4] if len(nums) > 4 else 0)  # idle + iowait
            return total, idle
    raise ValueError("no cpu line found")


def cpu_percent_from_proc_stat(prev: str, curr: str) -> float:
    prev_total, prev_idle = _parse_cpu_line(prev)
    curr_total, curr_idle = _parse_cpu_line(curr)

    dt = curr_total - prev_total
    didle = curr_idle - prev_idle
    if dt <= 0:
        return 0.0
    busy = dt - didle
    return max(0.0, min(100.0, (busy / dt) * 100.0))


def mem_percent_from_meminfo(meminfo: str) -> float:
    """
    Prefer MemAvailable when present (more realistic than MemFree).
    """
    total = None
    available = None
    free = None

    for line in meminfo.splitlines():
        if line.startswith("MemTotal:"):
            total = int(line.split()[1])
        elif line.startswith("MemAvailable:"):
            available = int(line.split()[1])
        elif line.startswith("MemFree:"):
            free = int(line.split()[1])

    if not total or total <= 0:
        return 0.0

    avail = available if available is not None else (free if free is not None else 0)
    used = max(0, total - avail)
    return max(0.0, min(100.0, (used / total) * 100.0))

