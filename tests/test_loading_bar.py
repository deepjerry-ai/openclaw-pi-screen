#!/usr/bin/env python3

import unittest


class TestLoadingBar(unittest.TestCase):
    def test_loading_bar_outline_and_fill(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore
        from openclaw_pi_screen.framebuffer import Framebuffer

        W, H = 84, 48
        base = bytes(bytearray(W * 6))  # blank base

        buf0 = boot_animation.render_loading_bar_overlay(base, progress=0.0)
        buf1 = boot_animation.render_loading_bar_overlay(base, progress=1.0)

        fb0 = Framebuffer(W, H)
        fb1 = Framebuffer(W, H)
        fb0.buf[:] = buf0
        fb1.buf[:] = buf1

        # Outline corners should be on at bottom bar.
        self.assertEqual(fb0.get_pixel(2, 44), 1)
        self.assertEqual(fb0.get_pixel(81, 44), 1)
        self.assertEqual(fb0.get_pixel(2, 47), 1)
        self.assertEqual(fb0.get_pixel(81, 47), 1)

        # At 0 progress, the interior should be mostly empty.
        self.assertEqual(fb0.get_pixel(3, 45), 0)

        # At 100%, interior should be filled.
        self.assertEqual(fb1.get_pixel(3, 45), 1)
        self.assertEqual(fb1.get_pixel(80, 46), 1)

    def test_loading_bar_rounding_full_threshold(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore

        inner_w, fill_w = boot_animation.loading_bar_fill_width(0.99)
        self.assertLess(fill_w, inner_w)

        # With rounding, a little below 1.0 can appear "full" on screen.
        inner_w2, fill_w2 = boot_animation.loading_bar_fill_width(0.994)
        self.assertEqual(inner_w2, inner_w)
        self.assertEqual(fill_w2, inner_w2)


if __name__ == "__main__":
    raise SystemExit(unittest.main())
