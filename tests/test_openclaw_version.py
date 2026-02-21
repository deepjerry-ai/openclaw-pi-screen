#!/usr/bin/env python3

import unittest


class TestOpenClawVersion(unittest.TestCase):
    def test_parse_openclaw_version_accepts_calendarish(self) -> None:
        from openclaw_pi_screen.openclaw_version import parse_openclaw_version

        self.assertEqual(parse_openclaw_version("openclaw 2026.2.6-3"), "2026.2.6-3")
        self.assertEqual(parse_openclaw_version("OpenClaw version: 2026.2.6-3\n"), "2026.2.6-3")

    def test_parse_openclaw_version_accepts_semverish(self) -> None:
        from openclaw_pi_screen.openclaw_version import parse_openclaw_version

        self.assertEqual(parse_openclaw_version("v0.4.12"), "0.4.12")
        self.assertEqual(parse_openclaw_version("0.4.12+build.7"), "0.4.12+build.7")

    def test_parse_openclaw_version_none_on_garbage(self) -> None:
        from openclaw_pi_screen.openclaw_version import parse_openclaw_version

        self.assertIsNone(parse_openclaw_version(""))
        self.assertIsNone(parse_openclaw_version("no version here"))


if __name__ == "__main__":
    raise SystemExit(unittest.main())

