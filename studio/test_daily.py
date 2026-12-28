"""No network, production approvals or production queue in these tests."""

import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import briefs
import comfy
import daily
import queue_art as q
import release
from PIL import Image


class LocalStudio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        store = patch.multiple(q, STORE=root, QUEUE=root / "candidates")
        store.start()
        self.addCleanup(store.stop)
        q.QUEUE.mkdir()

    def test_uncertain_job_never_resubmits(self):
        folder = q.STORE / "source"
        with (
            patch.object(comfy, "ready"),
            patch.object(comfy, "call", side_effect=TimeoutError) as call,
        ):
            with self.assertRaises(TimeoutError):
                comfy.generate(folder, {}, 100)
            with self.assertRaisesRegex(ValueError, "Uncertain"):
                comfy.generate(folder, {}, 100)
            self.assertEqual(call.call_count, 1)

    def test_only_matching_successful_receipt(self):
        folder = q.STORE / "src"
        with (
            patch.object(comfy, "ready"),
            patch.object(
                comfy,
                "call",
                side_effect=[
                    {"prompt_id": "pid"},
                    {"pid": {"prompt": [42, "pid", {"other": 1}]}},
                ],
            ),
            self.assertRaisesRegex(ValueError, "another graph"),
        ):
            comfy.generate(folder, {}, float("inf"))

    def test_day_runs_once_and_only_surfaces_shortlist(self):
        def fake_generate(folder, graph, deadline):
            folder.mkdir(parents=True)
            idx = graph["7"]["inputs"]["seed"] % 100
            path = folder / "source.png"
            if idx == 3:
                Image.new("RGB", (1792, 1264), "white").save(path)
            else:
                q.render(["silk", "ranges", "solstice"][idx], 42, (1792, 1264)).save(
                    path
                )
            return path

        with patch.object(comfy, "generate", side_effect=fake_generate) as generate:
            today = date(2026, 12, 28)
            a = daily.produce(today)
            self.assertEqual(len(a["shortlist"]), 2)
            self.assertEqual(a, daily.produce(today))
            self.assertEqual(generate.call_count, 4)
            self.assertEqual(len(q.batches()), 2)
            self.assertIn("rejected", a["entries"][3])
            for b in q.batches():
                self.assertFalse(q.approved(b))
                self.assertIn(q.valid(b)["device"], q.DEVICES)
                self.assertNotIn("prompt", q.load(b))

    def test_no_auto_without_specific_approval(self):
        b = q.create("silk", "iphone-duo", 11)
        token = q.digest(b / "manifest.json")
        q.write(b / "approved.json", {"manifest": token})
        self.assertFalse(q.can_publish(b))
        with patch.object(release, "run", side_effect=AssertionError):
            self.assertIn("No new", release.release(True, auto=True))
        c = q.create("ranges", "iphone-duo", 52)
        with self.assertRaises(ValueError):
            q.decide(c, "publish", token)
        q.decide(c, "publish", q.digest(c / "manifest.json"))
        self.assertTrue(q.can_publish(c))
        with self.assertRaises(ValueError):
            q.decide(c, "reject", q.digest(c / "manifest.json"))
        q.write(c / "manifest.json", {**q.load(c), "title": "changed"})
        self.assertFalse(q.can_publish(c))

    def test_rejections_not_released(self):
        b = q.create("ranges", "galaxy-z-fold8", 13)
        token = q.digest(b / "manifest.json")
        q.decide(b, "reject", token)
        self.assertFalse(q.approved(b))
        self.assertEqual(q.status(b), "rejected")
        with self.assertRaises(ValueError):
            q.decide(b, "publish", token)
        self.assertEqual(
            len({briefs.plan(date(2026, 12, 28), i)["recipe"] for i in range(4)}), 4
        )
