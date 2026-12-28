"""Public style discoverability and detail metadata, both languages."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_pages as site


class StyleTests(unittest.TestCase):
    def test_browse_and_filter_have_identical_membership(self):
        files = site.generate(site.PUBLIC)
        for lang in ("", "zh"):
            root = site.PUBLIC / lang
            prefix = "/zh/" if lang else "/"
            home = files[root / "index.html"]
            self.assertIn('href="' + prefix + 'styles/"', home)
            rows = json.loads(re.search(r'id="app-data">(.*?)</script>', home)[1])[
                "items"
            ]
            keys = {k for r in rows for k in r["topics"]}
            self.assertEqual(len(keys), 6)
            for k in keys:
                path = f"styles/{k}/"
                listing = files[root / path / "index.html"]
                self.assertIn(prefix + path, files[root / "styles/index.html"])
                self.assertIn(prefix + path, files[site.PUBLIC / "sitemap.xml"])
                self.assertIn(prefix + path, files[site.PUBLIC / "llms.txt"])
                expected = {r["id"] for r in rows if k in r["topics"]}
                self.assertGreaterEqual(len(expected), 3)
                self.assertEqual(
                    set(re.findall(r'<article data-id="([^"]+)"', listing)), expected
                )
                for ident in expected:
                    self.assertIn(
                        'href="' + prefix + path + '"',
                        files[root / "w" / ident / "index.html"],
                    )

    def test_detail_uses_real_device_and_clock(self):
        files = site.generate(site.PUBLIC)
        for lang in ("", "zh"):
            for path, html in files.items():
                if path.parent.parent != site.PUBLIC / lang / "w":
                    continue
                seq = json.loads(re.search(r'id="sequence">(.*?)</script>', html)[1])
                current = next(row for row in seq if row["id"] == path.parent.name)
                self.assertIn(current["fit"], html.split('id="sequence"')[0])
                self.assertIn(current["clock"], html.split('id="sequence"')[0])
                self.assertIn(
                    "iPhone Duo" if path.parent.name == "mist-04" else "Unfold Paper",
                    current["pageTitle"],
                )
                self.assertNotIn("4K", current["pageTitle"])
