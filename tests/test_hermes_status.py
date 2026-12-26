"""Offline fixtures only. No access to the operator's campaign."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hermes_status as status


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


class InventoryTest(unittest.TestCase):
    def test_approval_requires_both_and_skips_existing_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            campaign = root / "campaign"
            write(root / "config.json", {
                "site_repo": directory, "materials_parent": directory, "campaign": "campaign"
            })
            ids = ["waiting", "unlisted", "approved", "not-on-list"]
            write(root / "deck/iphone-duo-20.json", {"cards": [{"id": k} for k in ids]})
            write(root / "public/data/wallpapers.json", {
                "items": [{"id": "Unlisted", "status": "unlisted"}]
            })
            write(campaign / "review-approved.json", {"ids": ids[:3]})
            entries = {}
            for key in ids:
                batch = campaign / key
                entries[key] = {"batch": str(batch), "status": "packaged"}
                write(batch / "generation.json", {"status": "packaged_pending_review"})
                write(batch / "content.json", {"site_id": key})
                write(batch / "manifest.json", {
                    "visual_review": "pending" if key == "waiting" else "approved"
                })
            write(campaign / "ledger.json", {"cards": entries})
            report = status.inventory(root)
            self.assertEqual(report["catalog_published"], 0)
            self.assertEqual(report["approved_new_ids"], ["approved"])

    @patch.object(status, "probe")
    def test_receipt_checks_queue_then_history(self, probe):
        record = {"receipt": {"prompt_id": "id"}, "endpoint": "http://127.0.0.1:8000"}
        empty = {"queue_running": [], "queue_pending": []}
        probe.side_effect = [
            {"queue_running": [[0, "id"]]}, empty, {}, empty,
            {"id": {"status": {"status_str": "success"}}}, OSError()
        ]
        self.assertEqual(status.receipt_state(record), "queue_running")
        self.assertEqual(status.receipt_state(record), "absent_from_queue_and_history")
        self.assertEqual(status.receipt_state(record), "success")
        self.assertEqual(status.receipt_state(record), "probe_failed")
        self.assertEqual(status.receipt_state({}), "missing_receipt")
