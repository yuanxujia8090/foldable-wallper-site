"""Stage one reviewed release in isolation. Only --submit pushes a PR branch."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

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


def git_public(root, key):
    """Whitelist generated site output, never code or arbitrary tracked files."""
    run(root, "git", "add", "--", "public")
    run(root, "git", "diff", "--cached", "--check")
    paths = run(root, "git", "diff", "--cached", "--name-only").splitlines()
    allowed = {
        "public/data/wallpapers.json",
        "public/data/wallpapers.zh-Hans.json",
        "public/sitemap.xml",
        "public/llms.txt",
    }
    for path in paths:
        if path in allowed:
            continue
        if re.fullmatch(r"public/(?:[-a-zA-Z0-9_.]+/)*index\.html", path):
            continue
        if re.fullmatch(
            rf"public/previews/{re.escape(key)}-[a-f0-9]{{12}}-(240|480|800|1280)\.webp",
            path,
        ):
            continue
        if re.fullmatch(
            rf"public/originals/[a-z0-9-]+-{re.escape(key)}-[a-f0-9]{{16}}\.webp", path
        ):
            continue
        raise ValueError("Unexpected file in content release: " + path)
    if not {f"public/{p}w/{key}/index.html" for p in ("", "zh/")} <= set(paths):
        raise ValueError("Missing reviewed pages")


def confirm_head(root, branch):
    """Compare the whole proposed tree against main plus this exact local build."""
    ref = "refs/heads/" + branch
    run(root, "git", "fetch", "--depth", "1", "origin", ref)
    sha = run(root, "git", "rev-parse", "FETCH_HEAD")
    paths = run(root, "git", "diff", "--cached", "--name-only", sha).splitlines()
    if set(paths) - {"public/data/wallpapers.json"}:
        raise ValueError("Existing branch differs. Review before retry")
    if paths:
        old = json.loads(run(root, "git", "show", sha + ":public/data/wallpapers.json"))
        new = read(root / "public/data/wallpapers.json")
        for d in (old, new):
            d.pop("generated_at", None)
        if old != new:
            raise ValueError("Existing catalog differs")
    return sha


def merge_reviewed(root, batch, pr, sha):
    """Merge only a local, explicitly reviewed content PR at the verified SHA."""
    key = batch.name
    if (
        not q.can_publish(batch)
        or q.valid(batch)["id"] != key
        or pr["headRefName"] != "studio/" + key
        or pr["headRefOid"] != sha
        or pr["baseRefName"] != "main"
        or pr["state"] != "OPEN"
        or pr["isCrossRepository"]
        or pr["baseRefOid"] != run(root, "git", "rev-parse", "HEAD")
        or not re.fullmatch(r"[a-f0-9]{40}", sha)
    ):
        raise ValueError("Approval, base or PR head changed. Merge stopped")
    # GitHub checks the expected head again at merge time and enforces branch rules.
    run(
        root,
        "gh",
        "pr",
        "merge",
        str(pr["number"]),
        "--repo",
        REPO,
        "--squash",
        "--match-head-commit",
        sha,
    )
    if (
        run(
            root,
            "gh",
            "pr",
            "view",
            str(pr["number"]),
            "--repo",
            REPO,
            "--json",
            "state",
            "--jq",
            ".state",
        )
        != "MERGED"
    ):
        raise ValueError("Waiting for GitHub to confirm merge")


def propose(root, batch, day, auto, receipt):
    key = q.valid(batch)["id"]
    branch = "studio/" + key
    run(root, "git", "clone", "--depth", "1", "--branch", "main", REMOTE, ".")
    if not (root / "studio/release.py").is_file():
        raise ValueError("Site automation missing on main")

    def gh(*args):
        return run(root, "gh", "pr", *args, "--repo", REPO)

    fields = "number,headRefName,headRefOid,baseRefName,baseRefOid,isCrossRepository,url,state"
    matches = json.loads(
        gh(
            "list",
            "--base",
            "main",
            "--head",
            branch,
            "--state",
            "all",
            "--json",
            fields,
        )
    )
    matches = [p for p in matches if not p["isCrossRepository"]]
    if len(matches) > 1:
        raise ValueError("Multiple proposals for this ID")
    pr = matches[0] if matches else None
    if pr and pr["state"] != "OPEN":
        if pr["state"] == "MERGED":
            catalog = read(root / "public/data/wallpapers.json")
            if not any(
                i["id"] == key and i.get("sha256") == q.load(batch)["sha256"]
                for i in catalog["items"]
            ):
                raise ValueError("Merged content does not match approval")
        result = {"id": key, "date": day, "url": pr["url"], "state": pr["state"]}
        q.write(receipt, result)
        q.write(batch / "pr.json", result)
        return "Prior PR: " + pr["url"]
    current = json.loads(
        gh(
            "list",
            "--base",
            "main",
            "--state",
            "open",
            "--limit",
            "200",
            "--json",
            "headRefName",
        )
    )
    if any(
        p["headRefName"].startswith("studio/") and p["headRefName"] != branch
        for p in current
    ):
        return "Another studio PR is open"
    # Pin the content date across retries, even when the midnight boundary passes.
    attempt = batch / "attempt.json"
    if not attempt.exists():
        q.write(attempt, {"date": day, "manifest": q.digest(batch / "manifest.json")})
    intent = read(attempt)
    if intent["manifest"] != q.digest(batch / "manifest.json"):
        raise ValueError("Pending proposal changed")
    stage(root, batch, intent["date"])
    git_public(root, key)
    ref = "refs/heads/" + branch
    if run(root, "git", "ls-remote", "--heads", "origin", ref):
        sha = confirm_head(root, branch)
    elif pr:
        raise ValueError("Open PR has no matching local branch")
    else:
        run(root, "git", "commit", "-m", "Add reviewed wallpaper " + key)
        sha = run(root, "git", "rev-parse", "HEAD")
        run(root, "git", "push", "origin", "HEAD:" + ref)
        # Compare the base SHA in merge_reviewed to the cloned main tip.
        run(root, "git", "switch", "--detach", "origin/main")
    if not pr:
        url = gh(
            "create",
            "--base",
            "main",
            "--head",
            branch,
            "--title",
            "发布壁纸 " + key,
            "--body",
            "本机生成，已人工审核。已核对中英文详情、四档预览、机型专题和站点地图。",
        )
        pr = json.loads(gh("view", url, "--json", fields))
    result = {
        "id": key,
        "date": day,
        "url": pr["url"],
        "sha": sha,
        "state": pr["state"],
    }
    q.write(receipt, result)
    if auto:
        merge_reviewed(root, batch, pr, sha)
        result["state"] = "MERGED"
        q.write(receipt, result)
    q.write(batch / "pr.json", result)
    return pr["url"]


def release(submit, *, auto=False):
    day = datetime.now(q.TZ).date().isoformat()
    eligible = q.can_publish if auto else q.approved
    pending = [b for b in q.batches() if eligible(b) and not (b / "pr.json").exists()]
    pending.sort(
        key=lambda b: (
            not (b / "attempt.json").exists(),
            (b / "approved.json").stat().st_mtime_ns,
        )
    )
    receipt = q.STORE / f"release-{day}.json"
    if not pending:
        return "No new approved work"
    if submit and receipt.exists():
        current = read(receipt)
        if not any(b.name == current.get("id") for b in pending):
            return "No new approved work or daily limit reached"
        pending = [b for b in pending if b.name == current["id"]]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if not submit:
            for name in ("public", "scripts", "tests"):
                shutil.copytree(q.ROOT / name, root / name)
            return "Local simulation OK: " + stage(root, pending[0], day)
        return propose(root, pending[0], day, auto, receipt)


def production_get(path):
    # Cloudflare rejects Python's generic urllib agent. Identify our own verifier.
    req = Request(
        "https://unfoldpaper.com/" + path,
        headers={
            "User-Agent": "UnfoldPaper-DeploymentCheck/1.0 (+https://unfoldpaper.com/about/)"
        },
    )
    with urlopen(req, timeout=12) as response:
        if response.geturl().split("?")[0] != "https://unfoldpaper.com/" + path:
            raise ValueError("Redirect while verifying production")
        return response.read(10 * 1024 * 1024)


def deployed(m):
    """The merged commit and an actually served image are different signals."""
    items = json.loads(production_get("data/wallpapers.json"))["items"]
    item = next((row for row in items if row["id"] == m["id"]), None)
    path = "originals/" + image_name(m) + "-" + m["sha256"][:16] + ".webp"
    if (
        not item
        or item.get("sha256") != m["sha256"]
        or item["cdn_url"] != "https://unfoldpaper.com/" + path
    ):
        return False
    for lang in ("", "zh/"):
        if path.encode() not in production_get(lang + "w/" + m["id"] + "/"):
            return False
    return hashlib.sha256(production_get(path)).hexdigest() == m["sha256"]


def verify_pending(timeout=240):
    end = time.monotonic() + timeout
    pending = [
        b
        for b in q.batches()
        if q.can_publish(b)
        and q.status(b) == "submitted"
        and read(b / "pr.json").get("state") == "MERGED"
    ]
    while pending:
        for b in pending.copy():
            try:
                if deployed(q.valid(b)):
                    q.write(
                        b / "live.json", {"verified_at": datetime.now(q.TZ).isoformat()}
                    )
                    pending.remove(b)
            except (URLError, OSError, ValueError, KeyError):
                pass
        if not pending:
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(15)
    return True


def publish():
    """Serialize pushes, not user decisions. Check actual production separately."""
    with q.locked("release"):
        try:
            result = release(True, auto=True)
            if not verify_pending():
                result += " · 已合并，生产环境待核验"
            q.write(
                q.STORE / "last-release.json",
                {"message": result, "at": datetime.now(q.TZ).isoformat()},
            )
        except Exception as exc:
            q.write(
                q.STORE / "last-release.json",
                {"error": type(exc).__name__, "at": datetime.now(q.TZ).isoformat()},
            )
            raise
        return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--submit", action="store_true")
    p.add_argument(
        "--auto",
        action="store_true",
        help="Only explicit publish decisions, never legacy approvals",
    )
    args = p.parse_args()
    if args.auto and args.submit:
        print(publish())
    else:
        with q.locked("release"):
            print(release(args.submit, auto=args.auto))
