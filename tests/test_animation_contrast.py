#!/usr/bin/env python3

import unittest


class FakeLCD:
    WIDTH = 84
    HEIGHT = 48

    def __init__(self, contrast: int = 0xB1):
        self.contrast = contrast
        self.cmds: list[int] = []
        self.frames = 0

    def cmd(self, b: int) -> None:
        self.cmds.append(int(b) & 0xFF)

    def display(self, _buf) -> None:
        self.frames += 1


class TestAnimationContrast(unittest.TestCase):
    def test_evolution_scroll_temporarily_lowers_contrast(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore

        lcd = FakeLCD(contrast=0xB1)

        # Make scrolling minimal so the test runs fast.
        def fake_load(_path: str, *, target_h: int = 48, threshold: int = 128):
            strip_w = 85  # just 1px scroll
            pages = [bytearray([0] * strip_w) for _ in range(6)]
            return strip_w, pages

        old = boot_animation.load_strip_pages_from_png  # type: ignore[attr-defined]
        boot_animation.load_strip_pages_from_png = fake_load  # type: ignore[attr-defined]
        try:
            boot_animation.evolution_scroll_demo(lcd, px_per_s=9999.0, max_fps=999, hold_s=0.0, anim_contrast=0xA0)
        finally:
            boot_animation.load_strip_pages_from_png = old  # type: ignore[attr-defined]

        # Expect we entered extended instruction set, set contrast, then returned to basic,
        # and eventually restored original contrast.
        # We don't assert exact counts, only that both temp and original were issued.
        self.assertIn(0x21, lcd.cmds)
        self.assertIn(0x20, lcd.cmds)
        self.assertIn(0xA0, lcd.cmds)
        self.assertIn(0xB1, lcd.cmds)


if __name__ == "__main__":
    raise SystemExit(unittest.main())
