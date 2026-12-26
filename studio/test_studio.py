"""Offline integration tests with an isolated store, never the operator's queue."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import queue_art as q
import release
from PIL import Image


class Studio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        patcher = patch.multiple(q, STORE=root, QUEUE=root / "queue")
        patcher.start()
        self.addCleanup(patcher.stop)
        q.QUEUE.mkdir()

    def test_gate_and_build(self):
        b = q.create("silk", "iphone-duo", 239)
        self.assertEqual(q.create("silk", "iphone-duo", 239), b)
        with self.assertRaisesRegex(ValueError, "Review required"):
            release.stage(q.ROOT, b, "2026-12-26")
        with patch.object(release, "run", side_effect=AssertionError):
            self.assertIn("No new", release.release(True))
        q.write(b / "approved.json", {"manifest": q.digest(b / "manifest.json")})
        self.assertIn(b.name, release.release(False))
        q.write(b / "manifest.json", {**q.load(b), "title": "altered"})
        self.assertFalse(q.approved(b))
        (b / "original.webp").write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "Asset changed"):
            q.valid(b)

    def test_descriptive_filenames_keep_identity(self):
        m = {
            "id": "wp-42-silk",
            "device": "galaxy-z-fold8",
            "title": "Blue / Silk & Sea",
            "sha256": "a" * 64,
        }
        name = release.image_name(m)
        self.assertEqual(name, "galaxy-z-fold8-blue-silk-sea-wallpaper-wp-42-silk")
        m["title"] = "山 / .."
        self.assertEqual(release.image_name(m), "galaxy-z-fold8-wallpaper-wp-42-silk")

    def test_bad_assets(self):
        p = q.STORE / "a.webp"
        for size in [(16, 16), (2448, 1848)]:
            Image.new("RGB", size, "white").save(p)
            with self.assertRaises(ValueError):
                q.check(p, q.DEVICES["galaxy-z-fold8"], True)

    def test_daily_limit(self):
        b = q.create("ranges", "iphone-duo", 13)
        q.write(b / "approved.json", {"manifest": q.digest(b / "manifest.json")})
        day = q.datetime.now(q.TZ).date().isoformat()
        q.write(q.STORE / f"release-{day}.json", {})
        with patch.object(release, "run", side_effect=AssertionError):
            self.assertIn("daily limit", release.release(True))
