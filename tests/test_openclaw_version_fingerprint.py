#!/usr/bin/env python3

import os
import tempfile
import time
import unittest


class TestOpenClawVersionFingerprint(unittest.TestCase):
    def test_fingerprint_changes_when_file_changes(self) -> None:
        from openclaw_pi_screen.openclaw_version import fingerprint_path

        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "openclaw")
            with open(p, "wb") as f:
                f.write(b"v1")
            os.chmod(p, 0o755)
            fp1 = fingerprint_path(p)
            self.assertIsNotNone(fp1)

            # Ensure mtime changes on typical filesystems.
            time.sleep(0.01)
            with open(p, "wb") as f:
                f.write(b"v2-more-bytes")
            fp2 = fingerprint_path(p)
            self.assertIsNotNone(fp2)
            self.assertNotEqual(fp1, fp2)

    def test_fingerprint_tracks_symlink_target_changes(self) -> None:
        from openclaw_pi_screen.openclaw_version import fingerprint_path

        with tempfile.TemporaryDirectory() as td:
            target = os.path.join(td, "openclaw.mjs")
            with open(target, "wb") as f:
                f.write(b"node-script-v1")
            link = os.path.join(td, "openclaw")
            os.symlink("openclaw.mjs", link)  # relative symlink
            fp1 = fingerprint_path(link)
            self.assertIsNotNone(fp1)
            self.assertIsNotNone(fp1.link_target)
            self.assertIsNotNone(fp1.link_target_mtime_ns)

            time.sleep(0.01)
            with open(target, "wb") as f:
                f.write(b"node-script-v2")
            fp2 = fingerprint_path(link)
            self.assertIsNotNone(fp2)
            self.assertNotEqual(fp1, fp2)


class TestVersionCache(unittest.TestCase):
    def test_version_cache_roundtrip(self) -> None:
        from openclaw_pi_screen.openclaw_version import read_cached_version, write_cached_version

        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "cache.txt")
            self.assertIsNone(read_cached_version(p))
            write_cached_version(p, "2026.2.6-3")
            self.assertEqual(read_cached_version(p), "2026.2.6-3")
            # Overwrite with garbage should sanitize to None.
            write_cached_version(p, " \n")
            self.assertIsNone(read_cached_version(p))


if __name__ == "__main__":
    raise SystemExit(unittest.main())
