"""Check visible selection guidance in the generated bilingual pages."""

import json
import re
import sys
import unittest
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_pages as site


class WallpaperGuidance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = site.generate(site.PUBLIC)

    def test_series_notes_follow_the_selected_wallpaper(self):
        for lang in ("", "zh"):
            root = site.PUBLIC / lang
            detail = self.files[root / "w/mineral-10/index.html"]
            series = self.files[root / "series/mineral/index.html"]
            rows = json.loads(re.search(r'id="sequence">(.*?)</script>', detail)[1])
            notes = {r["id"]: r["clock"] for r in rows}
            self.assertNotEqual(notes["mineral-03"], notes["mineral-10"])
            for row in rows:
                page = self.files[root / "w" / row["id"] / "index.html"]
                tip = escape(row["clock"])
                self.assertIn(tip, page.split('id="sequence"')[0])
                card = series.split(f'<article data-id="{row["id"]}">')[1].split(
                    "</article>"
                )[0]
                self.assertIn(tip, card)
            self.assertIn(
                "左上" if lang else "upper left",
                notes["mineral-10"],
            )

    def test_device_captions_use_original_pixels_per_edge(self):
        for lang in ("", "zh"):
            for slug, pixels in (("galaxy-z-fold8", 182), ("pura-x-max", 15)):
                body = self.files[site.PUBLIC / lang / "devices" / slug / "index.html"]
                label = (
                    f"左右各裁约 {pixels} px"
                    if lang
                    else f"About {pixels} px off each side"
                )
                group = body.split("<h2>")[-1]
                self.assertIn(label, group)
                if label in group.split("<article")[0]:
                    self.assertEqual(group.count(label), 1)
                else:
                    card = group.split('<article data-id="paper-03">')[1].split(
                        "</article>"
                    )[0]
                    self.assertIn(label, card)
            exact = self.files[site.PUBLIC / lang / "devices/iphone-duo/index.html"]
            self.assertIn("<small>5340 × 3756</small>", exact)

    def device_example(self, sizes):
        site_config = site.read(site.PUBLIC / "config/site.json")
        model = {
            "test": {
                "name": "Test",
                "width": 1000,
                "height": 1000,
                "picks": [],
                "source": "https://example.org",
            }
        }
        rows = [
            {
                "id": name,
                "title": name,
                "ratio": "foldable",
                "w": w,
                "h": h,
                "cdn_url": f"https://example.org/{name}.webp",
            }
            for name, w, h in sizes
        ]
        items = site.build_items(rows, {}, site_config, False)
        pages = site.Pages(
            "https://example.org",
            False,
            items,
            site_config,
            model,
            {
                "site.css": "/site.css",
                "wallpapers.js": "/wallpapers.js",
                "app.js": "/app.js",
            },
        )
        pages.devices()
        return pages.routes["/devices/test/"]

    def test_repeat_crop_goes_above_the_grid(self):
        body = self.device_example([("first", 1080, 1000), ("second", 1080, 1000)])
        self.assertEqual(body.count("About 40 px off each side"), 1)
        self.assertIn("About 40 px off each side", body.split("<article")[0])

    def test_mixed_crop_directions_stay_with_their_cards(self):
        body = self.device_example([("wide", 1080, 1000), ("tall", 1000, 1060)])
        self.assertIn("<span>wide</span><small>About 40 px off each side</small>", body)
        self.assertIn(
            "<span>tall</span><small>About 30 px off top and bottom</small>", body
        )
