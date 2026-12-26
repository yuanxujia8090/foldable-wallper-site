import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_pages as site


class DeviceCollections(unittest.TestCase):
    def test_device_routes_and_native_crop(self):
        config = site.read(site.PUBLIC / "config/devices.json")
        files = site.generate(site.PUBLIC)
        for lang in ("", "zh"):
            folder = site.PUBLIC / lang / "devices"
            for slug, model in config.items():
                body = files[folder / slug / "index.html"]
                self.assertIn(model["source"], body)
                self.assertIn(model["name"], files[folder / "index.html"])
                self.assertIn(f"devices/{slug}/", files[site.PUBLIC / "llms.txt"])
                self.assertIn(f"devices/{slug}/", files[site.PUBLIC / "sitemap.xml"])
                self.assertIn(f"--ratio:{model['width']}/{model['height']}", body)

    def test_home_and_wallpapers_link_to_local_device_guides(self):
        files = site.generate(site.PUBLIC)
        devices = site.read(site.PUBLIC / "config/devices.json")
        for home in ("/", "/zh/"):
            root = site.PUBLIC / home.lstrip("/")
            for key, model in devices.items():
                href = f"{home}devices/{key}/"
                self.assertIn(f'href="{href}"', files[root / "index.html"])
                guide = files[root / "devices" / key / "index.html"]
                suffix = "内屏壁纸" if home == "/zh/" else "inner screen wallpapers"
                self.assertIn(f"<h1>{model['name']} {suffix}</h1>", guide)
                self.assertIn(
                    f'<meta name="description" content="{model["name"]}', guide
                )
            for path, body in files.items():
                if path.parent.parent != root / "w":
                    continue
                sequence = json.loads(
                    re.search(r'id="sequence">(.*?)</script>', body)[1]
                )
                for row in sequence:
                    page = files[root / "w" / row["id"] / "index.html"]
                    for link in row["guides"]:
                        self.assertIn(f'href="{link["href"]}"', page)
                        self.assertIn(link["label"], page)
                for slug, device in devices.items():
                    current = next(r for r in sequence if r["id"] == path.parent.name)
                    w, h = device["width"], device["height"]
                    exact = (
                        current["foldable"]
                        and current["w"] >= w
                        and current["h"] >= h
                        and current["w"] * h == current["h"] * w
                    )
                    self.assertEqual(f'href="{home}devices/{slug}/"' in body, exact)

    def test_filters_small_and_excessive_crop(self):
        d = site.read(site.PUBLIC / "config/devices.json")
        items = [
            {
                "id": str(w),
                "w": w,
                "h": h,
                "ratio": "foldable",
                "series": None,
                "date": "",
            }
            for w, h in [(2670, 1878), (5340, 3756), (1344, 944), (4100, 1900)]
        ]
        pages = site.Pages("https://example.com", False, items, {}, d, assets={})
        for entries in pages.collections.values():
            self.assertEqual({item["id"] for _, item in entries}, {"2670", "5340"})
        self.assertAlmostEqual(pages.collections["iphone-duo"][0][0], 0)
        self.assertGreater(pages.collections["galaxy-z-fold8"][0][0], 0.06)
