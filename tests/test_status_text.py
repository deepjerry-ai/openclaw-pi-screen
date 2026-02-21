#!/usr/bin/env python3

import unittest


class StatusTextTest(unittest.TestCase):
    def test_marquee_cycles_and_width(self) -> None:
        from openclaw_pi_screen.status_text import marquee  # type: ignore

        s = "Telegram: configured - default"
        out0 = marquee(s, width=14, offset=0)
        out1 = marquee(s, width=14, offset=1)
        self.assertEqual(len(out0), 14)
        self.assertEqual(len(out1), 14)
        self.assertNotEqual(out0, out1)

    def test_cpu_mem_readable(self) -> None:
        from openclaw_pi_screen.status_text import format_cpu_mem  # type: ignore

        line = format_cpu_mem(12.3, 34.9, width=14)
        self.assertIn("CPU", line)
        self.assertIn("%", line)
        self.assertLessEqual(len(line), 14)

    def test_tok_rem_readable(self) -> None:
        from openclaw_pi_screen.status_text import format_tok_rem  # type: ignore

        line = format_tok_rem("10k", 3, "389k", width=14)
        self.assertTrue(line.startswith("TOK"))
        self.assertIn("R", line)
        self.assertLessEqual(len(line), 14)

    def test_compute_bar_fill(self) -> None:
        from openclaw_pi_screen.status_text import compute_bar_fill  # type: ignore

        full, frac = compute_bar_fill(None, 10)
        self.assertEqual((full, frac), (0, 0.0))

        full, frac = compute_bar_fill(0, 10)
        self.assertEqual((full, frac), (0, 0.0))

        full, frac = compute_bar_fill(100, 10)
        self.assertEqual((full, frac), (10, 0.0))

        full, frac = compute_bar_fill(55, 10)
        self.assertIn(full, {5})
        self.assertGreater(frac, 0.0)
        self.assertLess(frac, 1.0)


if __name__ == "__main__":
    unittest.main()
