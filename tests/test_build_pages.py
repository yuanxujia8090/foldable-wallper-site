"""Check the generated pages, including the publish / replace / unlist lifecycle."""

import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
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
                    if link.startswith("/"):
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
            self.assertEqual(
                item["license"],
                origin + ("/zh/" if path.startswith("zh/") else "/") + "copyright/",
            )
            self.assertEqual([item["width"], item["height"]], [row["w"], row["h"]])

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
