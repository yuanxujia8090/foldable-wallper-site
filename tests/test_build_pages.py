"""Check the generated pages, including the publish / replace / unlist lifecycle."""

import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_pages as site


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.links = []
        self.meta = {}
        self.languages = {}
        self.canonical = None
        self.icons = set()
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "a":
            self.links.append(attr["href"])
        if tag == "meta":
            self.meta[attr.get("name") or attr.get("property")] = attr.get("content")
        if tag == "link" and attr.get("rel") == "canonical":
            self.canonical = attr["href"]
        if tag == "link" and attr.get("rel") == "alternate":
            self.languages[attr["hreflang"]] = attr["href"]
        if tag == "use":
            self.icons.add(attr["href"].split("#")[1])


class SiteTest(unittest.TestCase):
    def test_detail_navigation_and_responsive_images(self):
        public = ROOT / "public"
        pages = site.generate(public)
        for path, html in pages.items():
            if path.parent.parent.name != "w":
                continue
            with self.subTest(page=path):
                data = json.loads(re.search(r'id="sequence">(.*?)</script>', html)[1])
                current = next(i for i in data if i["id"] == path.parent.name)
                self.assertEqual(len(data), len({i["id"] for i in data}))
                if len(data) > 1:
                    self.assertEqual(html.count('class="frame"'), len(data))
                    self.assertIn('aria-current="true"', html)
                if current["srcset"]:
                    self.assertIn(f'imagesrcset="{current["srcset"]}"', html)
                    self.assertIn(f' srcset="{current["srcset"]}"', html)
                self.assertIn('id="viewer"', html)
                self.assertIn(
                    'href="'
                    + escape(current["full"].removeprefix("https://unfoldpaper.com"))
                    + '" download=',
                    html,
                )
                for row in data:
                    dest = path.parent.parent / row["id"] / "index.html"
                    self.assertIn(
                        "<title>" + escape(row["pageTitle"]) + "</title>", pages[dest]
                    )
                    for candidate in row["srcset"].split(", "):
                        if candidate:
                            url, width = candidate.split()
                            self.assertTrue((public / url[1:]).exists())
                            self.assertTrue(url.endswith("-" + width[:-1] + ".webp"))

    def test_first_paint_uses_one_light_preview_without_changing_downloads(self):
        public = ROOT / "public"
        files = site.generate(public)
        for lang in ("", "zh"):
            home = files[public / lang / "index.html"]
            data = json.loads(re.search(r'id="app-data">(.*?)</script>', home)[1])
            first = re.search(r'class="download" data-id="([^"]+)"', home)[1]
            item = next(i for i in data["items"] if i["id"] == first)
            preview = item["img"]["preview"]
            self.assertNotEqual(preview, item["img"]["full"])
            self.assertLess((public / preview.lstrip("/")).stat().st_size, 150_000)
            preload = f'rel="preload" as="image" href="{preview}"'
            self.assertEqual(home.count(preload), 1)
            self.assertLess(home.index(preload), home.index("application/ld+json"))
            self.assertEqual(home.count(f'<img src="{preview}"'), 2)
            candidates = re.search(r'imagesrcset="([^"]+)" imagesizes="([^"]+)"', home)
            self.assertIsNotNone(candidates)
            self.assertEqual(
                home.count(f' srcset="{candidates[1]}" sizes="{candidates[2]}"'), 2
            )
            grid = home.split('<div class="results">', 1)[1].split("</section>", 1)[0]
            self.assertNotIn("data-src", grid)
            self.assertNotIn("<noscript>", grid)
            self.assertEqual(grid.count('<img src="'), len(data["items"]))
            for row in data["items"]:
                images = row["img"]
                self.assertIn(f'<img src="{images["thumb"]}"', grid)
                self.assertIn(f'alt="{escape(row["alt"])}"', grid)
                self.assertNotIn(f'<img src="{images["full"]}"', home)
                detail = files[public / lang / "w" / row["id"] / "index.html"]
                self.assertIn(f'<img src="{images["preview"]}"', detail)
                self.assertIn(
                    f'href="{images["full"].removeprefix("https://unfoldpaper.com")}" download=',
                    detail,
                )
                for kind in ("preview", "thumb"):
                    if images[kind].startswith("/"):
                        self.assertTrue((public / images[kind][1:]).is_file())

    def test_local_preview_is_not_reused_when_source_changes(self):
        self.save()
        stem = site.preview_stem(self.item["id"], self.item["cdn_url"])
        path = self.public / "previews" / f"{stem}-1280.webp"
        path.parent.mkdir()
        path.write_bytes(b"test")
        home = self.public / "index.html"
        self.assertIn(f"/previews/{path.name}", site.generate(self.public)[home])
        self.item["cdn_url"] = "https://example.org/replaced.png"
        self.save()
        source = site.generate(self.public)[home]
        self.assertNotIn(f"/previews/{path.name}", source)
        self.assertIn('src="https://example.org/replaced.png"', source)

    def test_site_links_and_metadata(self):
        public = ROOT / "public"
        files = site.generate(public)
        origin = site.read(public / "config/site.json")["origin"].rstrip("/")
        tree = ElementTree.fromstring(files[public / "sitemap.xml"])
        urls = {loc.text for loc in tree.findall("{*}url/{*}loc")}
        icons = ElementTree.parse(public / "icons.svg")
        names = {i.get("id") for i in icons.findall("{*}symbol")}
        pages = {
            origin
            + "/"
            + path.relative_to(public).as_posix().removesuffix("index.html"): body
            for path, body in files.items()
            if path.name == "index.html"
        }
        self.assertEqual(urls, set(pages))
        for url, source in pages.items():
            with self.subTest(url=url):
                doc = Document(source)
                self.assertEqual(doc.canonical, url)
                self.assertEqual(set(doc.languages), {"en", "zh-Hans", "x-default"})
                self.assertEqual(doc.languages["x-default"], doc.languages["en"])
                self.assertLessEqual(set(doc.languages.values()), urls)
                self.assertLessEqual(doc.icons, names)
                for key in (
                    "description",
                    "og:title",
                    "og:image",
                    "og:description",
                    "og:url",
                ):
                    self.assertTrue(doc.meta[key])
                self.assertEqual(doc.meta["og:url"], url)
                for link in doc.links:
                    if link.startswith("/originals/"):
                        self.assertTrue((public / link[1:]).is_file())
                    elif link.startswith("/"):
                        self.assertIn(origin + re.split("[?#]", link)[0], urls)
                payloads = re.findall(
                    r'<script type="application/ld\+json">(.*?)</script>', source
                )
                self.assertEqual(len(payloads), 1)
                website, page = json.loads(payloads[0])["@graph"]
                self.assertEqual(page["url"], url)
                self.assertEqual(page["isPartOf"]["@id"], website["@id"])
                self.assertEqual(source.count("<h1"), 1)
                self.assertEqual(doc.meta["robots"], "max-image-preview:large")
                if url not in {origin + "/", origin + "/zh/"}:
                    crumbs = page["breadcrumb"]["itemListElement"]
                    self.assertEqual(crumbs[-1]["item"], url)
                    self.assertTrue(all(crumb["item"] in urls for crumb in crumbs))
                if page["@type"] == "ImageGallery":
                    listing = page["mainEntity"]
                    self.assertEqual(
                        listing["numberOfItems"], source.count('class="tile"')
                    )
                    for entry in listing["itemListElement"]:
                        self.assertIn(entry["url"], urls)
                self.assertNotRegex(
                    source, "picsum.photos|须父代理|死黑|换色复制|Batch Light"
                )

    def test_image_sitemap_and_usage_match_detail_pages(self):
        for folder in ("originals", "previews"):
            shutil.copytree(ROOT / "public" / folder, self.public / folder)
        files = site.generate(self.public)
        origin = site.read(self.public / "config/site.json")["origin"].rstrip("/")
        rows = site.read(self.catalog)["items"]
        expected = {
            origin + lang + "w/" + i["id"] + "/": i
            for lang in ("/", "/zh/")
            for i in rows
            if i.get("status", "published") == "published"
        }
        root = ElementTree.fromstring(files[self.public / "sitemap.xml"])
        found = {}
        for node in root:
            url = node.findtext("{*}loc")
            image = node.findtext("{*}image/{*}loc")
            if image:
                node_date = node.findtext("{*}lastmod")
                self.assertTrue(node_date)
                self.assertGreaterEqual(node_date, expected[url]["created_at"])
                found[url] = image
        self.assertEqual(set(found), set(expected))
        for url, src in found.items():
            row = expected[url]
            self.assertEqual(
                src,
                (row.get("img") or {}).get("full")
                or row.get("cdn_url_full")
                or row["cdn_url"],
            )
            path = url.removeprefix(origin + "/")
            source = files[self.public / path / "index.html"]
            data = re.search(
                r'<script type="application/ld\+json">(.*?)</script>', source
            )
            page = json.loads(data[1])["@graph"][1]
            item = page["mainEntity"]
            self.assertEqual(item["@type"], "ImageObject")
            self.assertEqual(item["contentUrl"], src)
            self.assertEqual(item["publisher"]["name"], "Unfold Paper")
            self.assertIn("Unfold Paper", item["creditText"])
            self.assertEqual(item["acquireLicensePage"], item["license"])
            self.assertIn(f'alt="{escape(item["description"])}"', source)
            self.assertEqual(
                item["license"],
                origin + ("/zh/" if path.startswith("zh/") else "/") + "copyright/",
            )
            self.assertEqual([item["width"], item["height"]], [row["w"], row["h"]])

    def test_sitemap_date_tracks_only_affected_content(self):
        def dates():
            files = site.generate(self.public)
            root = ElementTree.fromstring(files[self.public / "sitemap.xml"])
            return {
                n.findtext("{*}loc").removeprefix(
                    "https://unfoldpaper.com"
                ): n.findtext("{*}lastmod")
                for n in root
            }

        self.item.update(series="mist", w=2448, h=1848, created_at="2030-03-04")
        other = dict(self.item, id="second", series="paper", w=2584, h=1828)

        def save():
            self.catalog.write_text(json.dumps({"items": [self.item, other]}))

        save()
        before = dates()
        self.item["updated_at"] = "2030-03-10"
        save()
        after = dates()
        self.assertEqual(after, dates())
        for lang in ["/", "/zh/"]:
            for route in [
                "",
                "w/new-fold/",
                "series/mist/",
                "devices/",
                "devices/galaxy-z-fold8/",
            ]:
                self.assertEqual(before[lang + route], "2030-03-04")
                self.assertEqual(after[lang + route], "2030-03-10")
            for route in [
                "series/paper/",
                "devices/pura-x-max/",
                "w/second/",
                "about/",
            ]:
                self.assertEqual(after[lang + route], before[lang + route])
        self.item["updated_at"] = "2030-02-30"
        save()
        with self.assertRaisesRegex(ValueError, "new-fold"):
            dates()

    def test_guide_and_reading_index_only_link_to_existing_content(self):
        self.save()
        files = site.generate(self.public)
        for language in ("", "zh"):
            self.assertIn('id="faq"', files[self.public / language / "index.html"])
        index = files[self.public / "llms.txt"]
        self.assertNotIn("/series/", index)
        self.assertNotIn("/devices/", index)
        self.assertIn("/zh/copyright/", index)

    def setUp(self):
        capture = contextlib.redirect_stdout(io.StringIO())
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.public = Path(tmp.name)
        for folder in ("data", "config"):
            shutil.copytree(ROOT / "public" / folder, self.public / folder)
        for name in ("site.css", "app.js", "wallpapers.js", "detail.js"):
            shutil.copy(ROOT / "public" / name, self.public / name)
        self.catalog = self.public / "data/wallpapers.json"
        self.item = {
            "id": "new-fold",
            "title": "Tide",
            "w": 1344,
            "h": 944,
            "ratio": "foldable",
            "cdn_url": "https://example.org/original.png",
            "style": "minimal",
        }

    def save(self):
        self.catalog.write_text(json.dumps({"items": [self.item]}), encoding="utf-8")

    def test_asset_urls_follow_content_across_rebuilds(self):
        self.save()
        site.build(self.public)
        original = site.generate(self.public)
        for name in ("app.js", "wallpapers.js", "detail.js", "site.css"):
            with self.subTest(asset=name):
                asset = self.public / name
                data = asset.read_bytes()
                asset.write_bytes(data + b"\n/* updated */")
                self.assertEqual(site.build(self.public, check=True), 1)
                updated = site.generate(self.public)
                asset.write_bytes(data)
                self.assertEqual(site.build(self.public, check=True), 0)
                for path, html in original.items():
                    if path.suffix != ".html":
                        continue
                    if (
                        path.parent.name == "maker"
                        or (path.name == "404.html" and name != "site.css")
                        or (name == "detail.js" and path.parent.parent.name != "w")
                    ):
                        self.assertEqual(html, updated[path])
                        continue
                    pattern = rf'/{re.escape(name)}\?v=[0-9a-f]+(?=")'
                    old = re.findall(pattern, html)
                    new = re.findall(pattern, updated[path])
                    self.assertEqual(len(old), 1, path)
                    self.assertEqual(len(new), 1, path)
                    self.assertNotEqual(old, new, path)
                    self.assertEqual(html.replace(old[0], new[0]), updated[path])

    def test_build_replace_and_unlist(self):
        self.save()
        site.build(self.public)
        self.assertEqual(site.build(self.public, check=True), 0)
        detail = self.public / "w/new-fold/index.html"
        self.assertIn("Tide", detail.read_text())
        self.assertNotIn("5340", detail.read_text())
        self.item.update(
            title="Water </script> & light", cdn_url="https://example.org/new.png"
        )
        self.save()
        self.assertEqual(site.build(self.public, check=True), 1)
        self.assertIn("Tide", detail.read_text())
        site.build(self.public)
        for path in (detail, self.public / "index.html", self.public / "zh/index.html"):
            text = path.read_text()
            self.assertIn("Water &lt;/script&gt; &amp; light", text)
            self.assertIn("example.org/new.png", text)
            self.assertNotIn("example.org/original.png", text)
        other = self.public / "w/custom/index.html"
        other.parent.mkdir()
        other.write_text("hand-written")
        self.item["status"] = "unlisted"
        self.save()
        self.assertEqual(site.build(self.public, check=True), 1)
        self.assertTrue(detail.exists())
        site.build(self.public)
        self.assertFalse(detail.exists())
        self.assertFalse((self.public / "zh/w/new-fold/index.html").exists())
        self.assertNotIn("new-fold", (self.public / "sitemap.xml").read_text())
        self.assertEqual(other.read_text(), "hand-written")

    def test_reject_invalid_ids_and_images_before_writing(self):
        for key, value in (
            ("id", "../bad"),
            ("cdn_url", "javascript:alert(1)"),
            ("cdn_url", "https://picsum.photos/a"),
        ):
            with self.subTest(value=value):
                self.catalog.write_text(
                    json.dumps({"items": [{**self.item, key: value}]})
                )
                with self.assertRaises(ValueError):
                    site.build(self.public)
                self.assertFalse((self.public / "index.html").exists())
