#!/usr/bin/env python3

import unittest


class BootAnimationModuleTest(unittest.TestCase):
    def test_module_exports(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore

        self.assertTrue(callable(getattr(boot_animation, "boot_demo", None)))
        self.assertTrue(callable(getattr(boot_animation, "evolution_scroll_demo", None)))

    def test_scroll_defaults_are_not_too_fast(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore

        # User feedback: make scroll slower to reduce ghosting.
        self.assertEqual(boot_animation.SCROLL_PX_PER_S, 22.0)
        # Lower max refresh rate reduces visible flashing/tearing.
        self.assertEqual(boot_animation.SCROLL_MAX_FPS, 18)

    def test_boot_demo_only_runs_first_two_segments(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore

        calls: list[str] = []

        def splash_demo(_lcd, *, hold_s: float = 3.0) -> None:
            calls.append(f"splash:{hold_s}")

        def evolution_scroll_demo(_lcd, **_kw) -> None:
            calls.append("evolution")

        def nokia_handshake_demo(_lcd) -> None:
            calls.append("nokia")

        # Monkeypatch segment functions to avoid sleeps/hardware I/O.
        boot_animation.splash_demo = splash_demo
        boot_animation.evolution_scroll_demo = evolution_scroll_demo
        boot_animation.nokia_handshake_demo = nokia_handshake_demo

        boot_animation.boot_demo(object())

        self.assertEqual(calls, ["splash:3.0", "evolution"])

    def test_scroll_step_is_capped_to_reduce_ghosting(self) -> None:
        from openclaw_pi_screen import boot_animation  # type: ignore

        cap = boot_animation._cap_scroll_step  # type: ignore[attr-defined]
        # Never go backwards.
        self.assertEqual(cap(last_off=10, desired_off=8, max_step=1), 10)
        # Limit big jumps.
        self.assertEqual(cap(last_off=10, desired_off=20, max_step=1), 11)
        self.assertEqual(cap(last_off=10, desired_off=20, max_step=2), 12)
        # Allow small steps.
        self.assertEqual(cap(last_off=10, desired_off=11, max_step=1), 11)


if __name__ == "__main__":
    unittest.main()
