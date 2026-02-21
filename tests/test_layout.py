#!/usr/bin/env python3

import unittest


class LayoutTest(unittest.TestCase):
    def test_status_layout_is_safe_and_borderless(self) -> None:
        import main as pcd8544_test  # type: ignore

        # Expect a 6-line 8px grid so the last 7px-tall font line isn't clipped.
        self.assertEqual(pcd8544_test.STATUS_LINE_YS, [0, 8, 16, 24, 32, 40])
        self.assertLessEqual(max(pcd8544_test.STATUS_LINE_YS), 48 - 7)

        # Border wastes pixels on 84x48; keep it off for status pages.
        self.assertFalse(pcd8544_test.STATUS_DRAW_BORDER)


if __name__ == "__main__":
    unittest.main()

