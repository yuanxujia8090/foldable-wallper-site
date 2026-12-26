"""Page and image metadata generated from the same records as the visible gallery."""

from html import escape
from pathlib import PurePosixPath
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

from content import SERIES


def image_format(item):
    ext = PurePosixPath(urlsplit(item["img"]["full"]).path).suffix.lower()
    return {".webp": "WebP", ".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(
        ext, ""
    )


def page_graph(
    origin, home, slug, name, description, *, item=None, gallery=None, crumbs=()
):
    lang = "en" if home == "/" else "zh-Hans"
    base = origin + home
    url = base + slug
    website = {
        "@type": "WebSite",
        "@id": origin + "/#website",
        "url": origin + "/",
        "name": "Unfold Paper",
        "inLanguage": ["en", "zh-Hans"],
    }
    page = {
        "@type": "WebPage",
        "@id": url + "#page",
        "url": url,
        "inLanguage": lang,
        "name": name,
        "description": description,
        "isPartOf": {"@id": website["@id"]},
    }
    if item:
        page["@type"] = "ItemPage"
        image = {
            "@type": "ImageObject",
            "@id": url + "#image",
            "name": item["title"],
            "description": item["alt"],
            "contentUrl": item["img"]["full"],
            "thumbnailUrl": urljoin(origin, item["img"]["thumb"]),
            "width": item["w"],
            "height": item["h"],
            "license": base + "copyright/",
        }
        fmt = image_format(item)
        if fmt:
            image["encodingFormat"] = "image/" + fmt.lower()
        page["mainEntity"] = image
        page["primaryImageOfPage"] = {"@id": image["@id"]}
    elif gallery is not None:
        page["@type"] = "ImageGallery"
        page["mainEntity"] = {
            "@type": "ItemList",
            "numberOfItems": len(gallery),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": position,
                    "name": row["title"],
                    "url": base + "w/" + row["id"] + "/",
                    "image": urljoin(origin, row["img"]["thumb"]),
                }
                for position, row in enumerate(gallery, 1)
            ],
        }
    elif slug == "about/":
        page["@type"] = "AboutPage"
    if crumbs:
        page["breadcrumb"] = {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": position,
                    "name": label,
                    "item": origin + href,
                }
                for position, (href, label) in enumerate(crumbs, 1)
            ],
        }
    return {"@context": "https://schema.org", "@graph": [website, page]}


def social_image(cover):
    if not cover:
        return ""
    meta = {
        "og:image": cover["img"]["full"],
        "og:image:alt": cover["alt"],
        "og:image:width": cover["w"],
        "og:image:height": cover["h"],
    }
    fmt = image_format(cover)
    if fmt:
        meta["og:image:type"] = "image/" + fmt.lower()
    return "\n".join(
        f'<meta property="{key}" content="{escape(str(value))}">'
        for key, value in meta.items()
    )


def sitemap(origin, routes, items):
    images = {row["id"]: row["img"]["full"] for row in items}
    root = ET.Element(
        "urlset",
        {
            "xmlns": "http://www.sitemaps.org/schemas/sitemap/0.9",
            "xmlns:image": "http://www.google.com/schemas/sitemap-image/1.1",
        },
    )
    for route in routes:
        url = ET.SubElement(root, "url")
        ET.SubElement(url, "loc").text = origin + route
        if route.startswith(("/w/", "/zh/w/")):
            key = route.split("/")[-2]
            picture = ET.SubElement(url, "image:image")
            ET.SubElement(picture, "image:loc").text = images[key]
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def reading_index(origin, routes, devices):
    """Small optional Markdown directory of human-readable, canonical pages."""
    lines = [
        "# Unfold Paper",
        "",
        "> Wallpapers for foldable phone inner screens. Free downloads for personal, non-commercial use on your own devices. The folding preview is illustrative.",
        "",
        "## Gallery and guides",
        "",
    ]
    entries = [
        ("", "Foldable wallpapers", "折叠屏壁纸"),
        *((f"series/{key}/", *labels) for key, (labels, _) in SERIES.items()),
        ("devices/", "Browse by device", "按机型挑选"),
        *((f"devices/{key}/", model["name"], model["name"]) for key, model in devices.items()),
        ("about/", "About", "关于"),
        ("copyright/", "Usage terms", "版权说明"),
        ("privacy/", "Privacy", "隐私说明"),
    ]
    for slug, en, zh in entries:
        if "/" + slug in routes:
            lines.append(f"- [{en}]({origin}/{slug}) / [{zh}]({origin}/zh/{slug})")
    return "\n".join(
        [*lines, "", f"- [Page and image sitemap]({origin}/sitemap.xml)", ""]
    )
