#!/usr/bin/env python3

import unittest

from openclaw_pi_screen.framebuffer import Framebuffer, draw_text


class FramebufferTest(unittest.TestCase):
    def test_fill_rect_dither_has_expected_pattern(self) -> None:
        fb = Framebuffer(8, 8)
        fb.clear()

        # Should exist and fill in a checker-like pattern.
        fb.fill_rect_dither(0, 0, 7, 7, True)

        ones = sum(bin(b).count("1") for b in fb.buf)
        self.assertGreater(ones, 0)
        self.assertLess(ones, 64)  # not fully filled

    def test_draw_text_scaled_increases_ink(self) -> None:
        fb1 = Framebuffer(84, 48)
        fb1.clear()
        draw_text(fb1, 0, 0, "NOKIA")
        ones1 = sum(bin(b).count("1") for b in fb1.buf)
        self.assertGreater(ones1, 0)

        fb2 = Framebuffer(84, 48)
        fb2.clear()
        # Should exist; scaled text should use more pixels.
        from openclaw_pi_screen.framebuffer import draw_text_scaled  # type: ignore

        draw_text_scaled(fb2, 0, 0, "NOKIA", scale=2)
        ones2 = sum(bin(b).count("1") for b in fb2.buf)
        self.assertGreater(ones2, ones1)

    def test_blit_mono_sets_pixels(self) -> None:
        fb = Framebuffer(10, 8)
        fb.clear()

        # 3x3 X shape
        w, h = 3, 3
        rows = [
            0b101,
            0b010,
            0b101,
        ]

        # Should exist
        fb.blit_rows(w, h, rows, 1, 2)
        self.assertEqual(fb.get_pixel(1, 2), 1)
        self.assertEqual(fb.get_pixel(2, 3), 1)
        self.assertEqual(fb.get_pixel(3, 4), 1)
        self.assertEqual(fb.get_pixel(2, 2), 0)

    def test_required_glyphs_render(self) -> None:
        fb = Framebuffer(84, 48)
        fb.clear()
        draw_text(fb, 0, 0, "VMTU")
        ones = sum(bin(b).count("1") for b in fb.buf)
        self.assertGreater(ones, 0)


if __name__ == "__main__":
    unittest.main()
