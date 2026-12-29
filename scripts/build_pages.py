"""Build the bilingual static site from the published catalogue, or check for drift."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from content import SERIES, STYLES
from discovery import content_dates, reading_index, sitemap
from pages import GENERATED, Pages
from topics import TOPICS, topics_for

PUBLIC = Path(__file__).resolve().parents[1] / "public"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def https(value):
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or "picsum.photos" in value:
        raise ValueError(f"Invalid public URL: {value}")
    return value


def preview_stem(key, full):
    # Replacing an original under the same ID must not reuse its old preview.
    version = hashlib.sha256(full.encode()).hexdigest()[:12]
    return f"{key}-{version}"


def display_image(public, stem, width, fallback):
    path = f"previews/{stem}-{width}.webp"
    return "/" + path if (public / path).is_file() else fallback


def build_items(rows, translations, config, zh, public=PUBLIC):
    seen = set()
    items = []
    for row in rows:
        if row.get("status", "published") != "published":
            continue
        key = row["id"]
        if (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", key)
            or key.casefold() in seen
        ):
            raise ValueError(f"Invalid or duplicate wallpaper ID: {key}")
        seen.add(key.casefold())
        images = row.get("img") or {}
        full = https(
            images.get("full") or row.get("cdn_url_full") or row.get("cdn_url") or ""
        )
        thumb = https(images.get("thumb") or full)
        preview = https(images.get("preview") or row.get("cdn_url_preview") or full)
        stem = preview_stem(key, full)
        if full.startswith("https://unfoldpaper.com/originals/") and public is not None:
            name = full.split("/originals/", 1)[1]
            if not re.fullmatch(r"[a-z0-9-]+[.]webp", name):
                raise ValueError(f"{key}: unsafe original path")
            original = public / "originals" / name
            if original.is_symlink() or hashlib.sha256(
                original.read_bytes()
            ).hexdigest() != row.get("sha256"):
                raise ValueError(f"{key}: original content mismatch")
            for width in (240, 480, 800, 1280):
                asset = public / "previews" / f"{stem}-{width}.webp"
                if not asset.is_file() or asset.stat().st_size == 0:
                    raise ValueError(f"{key}: missing {width}px preview")
        thumb = display_image(public, stem, 480, thumb)
        preview = display_image(public, stem, 1280, preview)
        candidates = []
        for width in (480, 800, 1280):
            src = display_image(public, stem, width, None)
            if src:
                candidates.append(f"{src} {width}w")
        local = translations.get(key, {})
        title_en = re.sub(
            r"\s*—\s*iPhone Duo wallpaper$",
            "",
            row.get("title") or key,
            flags=re.IGNORECASE,
        )
        title_zh = re.sub(
            r"｜\s*iphone duo 壁纸$",
            "",
            local.get("title") or title_en,
            flags=re.IGNORECASE,
        )
        title = title_zh if zh else title_en
        alt = (local.get("alt") if zh else None) or row.get("alt") or title
        series = row.get("series")
        if series and series not in SERIES:
            raise ValueError(f"{key}: unknown series {series}")
        style = row.get("style", "")
        labels = STYLES.get(style, (style, style))
        keywords = [
            title_en,
            title_zh,
            key,
            *labels,
            *row.get("tags", []),
            *local.get("searchTerms", []),
            row.get("alt") or title_en,
            local.get("alt") or title_zh,
            *row.get("device_tags", []),
        ]
        topics = topics_for(row)
        for topic in topics:
            keywords.extend(TOPICS[topic][0])
        if series:
            keywords.extend(SERIES[series][0])
        if row.get("ratio") == "foldable":
            keywords.append("折叠屏壁纸 foldable wallpaper")
        w, h = row["w"], row["h"]
        if not all(isinstance(n, int) and n > 0 for n in (w, h)):
            raise ValueError(f"{key}: missing dimensions")
        items.append(
            {
                "id": key,
                "title": title,
                "alt": alt,
                "style": style,
                "topics": topics,
                "label": labels[zh],
                "series": series,
                "collection": SERIES[series][0][zh] if series else "",
                "w": w,
                "h": h,
                "ratio": row.get("ratio"),
                "img": {"thumb": thumb, "preview": preview, "full": full},
                "strip": display_image(public, stem, 240, thumb),
                "srcset": ", ".join(candidates) if preview.startswith("/") else "",
                "download_filename": row.get("download_filename", ""),
                "darkClock": row.get("dark_clock", key in config.get("dark_clock", [])),
                "search": " ".join(dict.fromkeys(keywords)),
                "date": row.get("created_at", ""),
            }
        )
    return sorted(items, key=lambda i: i["date"], reverse=True)


def generate(public):
    # Pages serves these files at stable paths. Give each revision a fresh browser cache key.
    assets = {}
    for name in ("site.css", "app.js", "wallpapers.js", "detail.js"):
        version = hashlib.sha256((public / name).read_bytes()).hexdigest()[:12]
        assets[name] = f"/{name}?v={version}"
    for name in ("maker/style.css", "maker/app.js"):
        source = public / name
        if not source.is_file():
            source = PUBLIC / name
        version = hashlib.sha256(source.read_bytes()).hexdigest()[:12]
        assets[name] = f"/{name}?v={version}"
    config = read(public / "config/site.json")
    device = read(public / "config/devices.json")
    origin = https(config["origin"].rstrip("/"))
    rows = read(public / "data/wallpapers.json")["items"]
    translations = read(public / "data/wallpapers.zh-Hans.json")
    routes = {}
    for zh in (False, True):
        items = build_items(rows, translations, config, zh, public)
        site = Pages(origin, zh, items, config, device, assets)
        if not zh:
            catalog = items
            dates = content_dates(site, rows, config.get("page_updates", {}))
        routes.update(site.render())
    files = {
        public / route.lstrip("/") / "index.html": body
        for route, body in routes.items()
    }
    english = {i["id"]: i["title"] for i in catalog}
    backgrounds = []
    lettering = read(Path(__file__).with_name("lettering.json"))
    for item in items:
        if item["id"] not in lettering:
            continue
        fits = [
            key
            for key, pairs in site.collections.items()
            if any(i["id"] == item["id"] for _, i in pairs)
        ]
        if not fits:
            continue
        backgrounds.append(
            {
                **{key: item[key] for key in ("id", "w", "h", "darkClock", "title")},
                "en": english[item["id"]],
                "devices": fits,
                "preview": item["img"]["preview"],
                "full": item["img"]["full"].removeprefix(origin)
                if item["img"]["full"].startswith(origin + "/originals/")
                else item["img"]["full"],
                **lettering[item["id"]],
            }
        )
    files[public / "maker/catalog.json"] = (
        json.dumps(
            {"devices": device, "items": backgrounds}, ensure_ascii=False, indent=2
        )
        + "\n"
    )
    files[public / "404.html"] = Pages.not_found(assets["site.css"])
    for path, body in files.items():
        if "picsum.photos" in body:
            raise ValueError(f"{path}: placeholder image in output")
    files[public / "robots.txt"] = (
        f"User-agent: *\nAllow: /\n\nSitemap: {origin}/sitemap.xml\n"
    )
    files[public / "sitemap.xml"] = sitemap(origin, routes, catalog, dates)
    files[public / "llms.txt"] = reading_index(origin, routes, device)
    return files


def build(public, check=False):
    files = generate(public)
    changed = [
        p
        for p, body in files.items()
        if not p.exists() or p.read_text(encoding="utf-8") != body
    ]
    # Only pages previously written by this generator may be pruned on unpublish.
    stale = [
        p
        for p in public.rglob("index.html")
        if p not in files and p.read_text(encoding="utf-8").startswith(GENERATED)
    ]
    for path in changed + stale:
        if check:
            print("drift:", path.relative_to(public))
        elif path in files:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(files[path], encoding="utf-8")
        else:
            path.unlink()
            if not any(path.parent.iterdir()):
                path.parent.rmdir()
    print(f"{len(files)} outputs, {len(changed)} changed, {len(stale)} obsolete")
    return int(check and bool(changed or stale))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Report drift without writing files"
    )
    try:
        raise SystemExit(build(PUBLIC, parser.parse_args().check))
    except (ValueError, KeyError, OSError) as err:
        raise SystemExit(f"Build failed: {err}") from err
