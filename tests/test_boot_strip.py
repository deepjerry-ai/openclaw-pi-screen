#!/usr/bin/env python3

import os
import unittest


def _asset_path(name: str) -> str:
    here = os.path.dirname(os.path.dirname(__file__))
    return os.path.join(here, "assets", name)


class BootStripTest(unittest.TestCase):
    def test_decode_png_reads_evolution_asset(self) -> None:
        from openclaw_pi_screen.png_decode import decode_png  # type: ignore

        w, h, mode, raw = decode_png(_asset_path("evolution.png"))
        self.assertEqual((w, h), (2042, 500))
        self.assertEqual(mode, "RGB")
        self.assertEqual(len(raw), w * h * 3)

    def test_load_strip_pages_dimensions(self) -> None:
        from openclaw_pi_screen.boot_strip import load_strip_pages_from_png  # type: ignore

        strip_w, pages = load_strip_pages_from_png(_asset_path("evolution.png"), target_h=48, threshold=128)
        self.assertEqual(len(pages), 6)
        # 2042x500 scaled to h=48 => w ~= round(2042*48/500)=196
        self.assertIn(strip_w, {195, 196, 197})
        for p in pages:
            self.assertEqual(len(p), strip_w)

    def test_scroll_frame_copy_is_in_bounds(self) -> None:
        from openclaw_pi_screen.boot_strip import load_strip_pages_from_png  # type: ignore
        from openclaw_pi_screen.framebuffer import Framebuffer  # type: ignore

        strip_w, pages = load_strip_pages_from_png(_asset_path("evolution.png"), target_h=48, threshold=128)
        fb = Framebuffer(84, 48)
        max_off = max(0, strip_w - 84)
        for off in {0, max_off // 2, max_off}:
            for page in range(6):
                fb.buf[page * 84 : (page + 1) * 84] = pages[page][off : off + 84]
        self.assertGreater(sum(1 for b in fb.buf if b), 0)


if __name__ == "__main__":
    unittest.main()

