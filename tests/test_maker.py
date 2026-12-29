import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_pages


class Maker(unittest.TestCase):
    def test_published_catalog_and_editor(self):
        public = ROOT / "public"
        files = build_pages.generate(public)
        for home in (public, public / "zh"):
            self.assertIn("/maker/", files[home / "index.html"])
            page = files[home / "maker/index.html"]
            self.assertIn('id="moveText"', page)
            for module in ("account", "render"):
                self.assertIn(f'rel="modulepreload" href="/maker/{module}.js"', page)
            self.assertIn('as="fetch" href="/maker/catalog.json" crossorigin', page)
            self.assertNotIn("127.0.0.1", page)
            self.assertNotIn("api.luee.net", page)
            self.assertIn(
                "一句话壁纸" if home.name == "zh" else "Quote wallpaper", page
            )
        catalog = json.loads(files[public / "maker/catalog.json"])
        self.assertEqual(len(catalog["devices"]), 3)
        for row in catalog["items"]:
            self.assertTrue((public / row["preview"][1:]).is_file())
            self.assertTrue(
                row["full"].startswith(
                    ("/originals/", "https://img.unfoldpaper.com/wallpapers/")
                )
            )
