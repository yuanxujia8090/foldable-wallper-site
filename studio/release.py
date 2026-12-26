"""Stage one reviewed release in isolation. Only --submit pushes a PR branch."""

import argparse
import fcntl
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import queue_art as q
from PIL import Image

REPO = "yuanxujia8090/foldable-wallper-site"
REMOTE = f"git@github.com:{REPO}.git"


def run(root, *args):
    return subprocess.run(
        args, cwd=root, text=True, stdout=subprocess.PIPE, check=True, timeout=180
    ).stdout.strip()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def image_name(manifest):
    """Stable, URL-safe name for new releases. Retain the ID for repeated titles."""
    title = re.sub(r"[^a-z0-9]+", "-", manifest["title"].lower())[:60].strip("-")
    parts = (manifest["device"], title, "wallpaper", manifest["id"])
    return "-".join(part for part in parts if part)


def stage(root, batch, day):
    if not q.approved(batch):
        raise ValueError("Review required")
    m = q.valid(batch)
    key = m["id"]
    public = root / "public"
    catalog = public / "data/wallpapers.json"
    translations = public / "data/wallpapers.zh-Hans.json"
    doc, zh = read(catalog), read(translations)
    if key in zh or any(
        i["id"].casefold() == key or i.get("sha256") == m["sha256"]
        for i in doc["items"]
    ):
        raise ValueError("Existing or retired asset")
    device = read(public / "config/devices.json")[m["device"]]
    if device != q.DEVICES[m["device"]]:
        raise ValueError("Device configuration changed")
    filename = image_name(m)
    name = filename + "-" + m["sha256"][:16] + ".webp"
    original = public / "originals" / name
    original.parent.mkdir(exist_ok=True)
    if original.exists():
        raise ValueError("Original already exists")
    shutil.copyfile(batch / "original.webp", original)
    if q.digest(original) != m["sha256"] or not q.approved(batch):
        raise ValueError("Candidate changed while staging")
    url = "https://unfoldpaper.com/originals/" + name
    stem = key + "-" + hashlib.sha256(url.encode()).hexdigest()[:12]
    for width in (240, 480, 800, 1280):
        output = public / "previews" / f"{stem}-{width}.webp"
        run(
            root,
            "cwebp",
            "-quiet",
            "-resize",
            str(width),
            "0",
            "-m",
            "5",
            "-q",
            "74" if width == 240 else "82",
            str(original),
            "-o",
            str(output),
        )
        with Image.open(output) as preview:
            preview.load()
            if preview.width != width or preview.format != "WEBP":
                raise ValueError("Invalid preview")
    item = {
        k: m[k]
        for k in (
            "id",
            "title",
            "style",
            "series",
            "tags",
            "alt",
            "dark_clock",
            "sha256",
        )
    }
    item.update(
        w=device["width"],
        h=device["height"],
        ratio="foldable",
        device_tags=["foldable", device["name"]],
        created_at=day,
        status="published",
        batch_id="studio-" + day,
        cdn_url=url,
        download_filename=filename + ".webp",
    )
    doc["items"].append(item)
    doc.update(
        batch_id=item["batch_id"],
        generated_at=datetime.now(q.TZ).isoformat(timespec="seconds"),
    )
    zh[key] = m["zh"]
    q.write(catalog, doc)
    q.write(translations, zh)
    run(root, "python3", "-B", "scripts/build_pages.py")
    run(root, "bash", "scripts/smoke_local.sh")
    for lang in ("", "zh/"):
        for page in ("", f"w/{key}/", f"devices/{m['device']}/"):
            if key not in (public / lang / page / "index.html").read_text():
                raise ValueError(f"Not listed in {lang}{page}")
    if url not in (public / "sitemap.xml").read_text():
        raise ValueError("Original missing from sitemap")
    return key


def release(submit):
    day = datetime.now(q.TZ).date().isoformat()
    queue = [b for b in q.batches() if q.approved(b) and not (b / "pr.json").exists()]
    receipt = q.STORE / f"release-{day}.json"
    if not queue or (submit and receipt.exists()):
        return "No new approved work or daily limit reached"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if not submit:
            for name in ("public", "scripts", "tests"):
                shutil.copytree(q.ROOT / name, root / name)
            return "Local simulation OK: " + stage(root, queue[0], day)
        run(root, "git", "clone", "--depth", "1", "--branch", "main", REMOTE, ".")
        if not (root / "studio/release.py").is_file():
            raise ValueError("Waiting for the site automation PR to merge")

        def gh(*args):
            return run(root, "gh", "pr", *args, "--repo", REPO)

        current = json.loads(
            gh("list", "--base", "main", "--state", "open", "--json", "headRefName,url")
        )
        if any(pr["headRefName"].startswith("studio/") for pr in current):
            return "A studio PR is already open"
        batch = queue[0]
        key = q.valid(batch)["id"]
        branch = "studio/" + key
        existing = json.loads(
            gh("list", "--head", branch, "--state", "all", "--json", "url,state")
        )
        if existing:
            q.write(batch / "pr.json", existing[0])
            return "Already proposed: " + existing[0]["url"]
        stage(root, batch, day)
        run(root, "git", "add", "--", "public")
        run(root, "git", "diff", "--cached", "--check")
        # A failed PR request may leave a branch behind. Reuse it only if the
        # entire staged public tree matches, ignoring the generation timestamp.
        ref = "refs/heads/" + branch
        if run(root, "git", "ls-remote", "--heads", "origin", ref):
            run(root, "git", "fetch", "--depth", "1", "origin", ref)
            paths = run(
                root, "git", "diff", "--cached", "--name-only", "FETCH_HEAD"
            ).splitlines()
            if set(paths) - {"public/data/wallpapers.json"}:
                raise ValueError("Existing branch differs. Review before retry")
            old = json.loads(
                run(root, "git", "show", "FETCH_HEAD:public/data/wallpapers.json")
            )
            new = read(root / "public/data/wallpapers.json")
            for d in (old, new):
                d.pop("generated_at", None)
            if old != new:
                raise ValueError("Existing catalog differs")
        else:
            run(root, "git", "commit", "-m", f"Add reviewed wallpaper {key}")
            run(root, "git", "push", "origin", "HEAD:" + ref)
        url = gh(
            "create",
            "--base",
            "main",
            "--head",
            branch,
            "--title",
            "发布壁纸 " + key,
            "--body",
            "本地程序绘制，人工审图通过。已检查中英文页面、四档预览、机型专题和站点地图。请核对 Pages 预览后手动合并。",
        )
        result = {"id": key, "url": url, "date": day}
        q.write(receipt, result)
        q.write(batch / "pr.json", result)
        return url


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--submit", action="store_true")
    args = p.parse_args()
    q.STORE.mkdir(exist_ok=True, parents=True)
    with (q.STORE / "queue.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print(release(args.submit))
