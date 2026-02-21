#!/usr/bin/env python3

import unittest

from openclaw_pi_screen.system_stats import cpu_percent_from_proc_stat, mem_percent_from_meminfo


class SystemStatsTest(unittest.TestCase):
    def test_cpu_percent_from_proc_stat(self) -> None:
        # Two snapshots, 50% busy between them.
        # total delta = 200, idle delta = 100 => busy=100 => 50%
        s1 = "cpu  100 0 100 300 0 0 0 0 0 0\n"
        s2 = "cpu  150 0 150 400 0 0 0 0 0 0\n"
        p = cpu_percent_from_proc_stat(s1, s2)
        self.assertAlmostEqual(p, 50.0, delta=0.01)

    def test_mem_percent_from_meminfo(self) -> None:
        mi = (
            "MemTotal:       1000 kB\n"
            "MemFree:         100 kB\n"
            "MemAvailable:    400 kB\n"
        )
        # Use available when present: used = 1000-400 = 600 => 60%
        self.assertAlmostEqual(mem_percent_from_meminfo(mi), 60.0, delta=0.01)


if __name__ == "__main__":
    unittest.main()
