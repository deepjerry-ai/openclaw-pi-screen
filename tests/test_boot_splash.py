#!/usr/bin/env python3

import os
import unittest


class TestBootSplash(unittest.TestCase):
    def test_splash_asset_decodes(self) -> None:
        from openclaw_pi_screen.png_decode import decode_png

        here = os.path.dirname(os.path.dirname(__file__))
        p = os.path.join(here, "assets", "openclaw_pi_screen.png")
        w, h, mode, raw = decode_png(p)
        self.assertGreater(w, 0)
        self.assertGreater(h, 0)
        self.assertIn(mode, ("RGB", "RGBA", "L"))
        self.assertTrue(len(raw) > 0)

    def test_splash2_asset_decodes(self) -> None:
        from openclaw_pi_screen.png_decode import decode_png

        here = os.path.dirname(os.path.dirname(__file__))
        p = os.path.join(here, "assets", "openclaw_pi_screen2.png")
        w, h, mode, raw = decode_png(p)
        self.assertGreater(w, 0)
        self.assertGreater(h, 0)
        self.assertIn(mode, ("RGB", "RGBA", "L"))
        self.assertTrue(len(raw) > 0)

    def test_splash_asset_auto_layout_rows(self) -> None:
        from openclaw_pi_screen.boot_strip import load_mono_rows_cover_from_png

        here = os.path.dirname(os.path.dirname(__file__))
        p = os.path.join(here, "assets", "openclaw_pi_screen.png")
        w, h, rows = load_mono_rows_cover_from_png(p, target_w=84, target_h=48, threshold=128, crop=True)
        self.assertEqual(w, 84)
        self.assertEqual(h, 48)
        self.assertEqual(len(rows), h)

    def test_splash2_asset_auto_layout_rows(self) -> None:
        from openclaw_pi_screen.boot_strip import load_mono_rows_cover_from_png

        here = os.path.dirname(os.path.dirname(__file__))
        p = os.path.join(here, "assets", "openclaw_pi_screen2.png")
        w, h, rows = load_mono_rows_cover_from_png(p, target_w=84, target_h=48, threshold=160, crop=True)
        self.assertEqual(w, 84)
        self.assertEqual(h, 48)
        self.assertEqual(len(rows), h)

    def test_render_png_splash_buf_returns_framebuffer(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore

        here = os.path.dirname(os.path.dirname(__file__))
        p = os.path.join(here, "assets", "openclaw_pi_screen2_84x48.png")
        buf = boot_animation._render_splash_base_buf(p)  # type: ignore[attr-defined]
        self.assertIsNotNone(buf)
        self.assertEqual(len(buf or b""), 84 * 6)


if __name__ == "__main__":
    raise SystemExit(unittest.main())
