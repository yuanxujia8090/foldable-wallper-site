"""Offline renderer, review queue and quality checks. No network or AI."""

import argparse
import fcntl
import hashlib
import json
import re
from contextlib import contextmanager
from datetime import datetime
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import numpy as np
from art import RECIPES, render
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STORE = Path.home() / ".local/state/unfoldpaper"
QUEUE = STORE / "candidates"
DEVICES = json.loads((ROOT / "public/config/devices.json").read_text())
TZ = ZoneInfo("Asia/Shanghai")


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(path, device, dark):
    with Image.open(path) as image:
        if (
            image.format != "WEBP"
            or image.mode != "RGB"
            or getattr(image, "n_frames", 1) != 1
        ):
            raise ValueError("Require a single opaque RGB WebP")
        if (
            image.size != (device["width"], device["height"])
            or path.stat().st_size > 8 * 1024 * 1024
        ):
            raise ValueError("Non-native size or above 8 MiB")
        if image.info.get("exif") or image.info.get("xmp"):
            raise ValueError("Private metadata")
        image.load()
        a = np.asarray(image.resize((256, 180)), dtype=float) / 255
        light = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) @ [
            0.2126,
            0.7152,
            0.0722,
        ]
        zone = light[15:50, 84:172]
        contrast = (zone + 0.05) / 0.05 if dark else 1.05 / (zone + 0.05)
        score = float(np.percentile(contrast, 10))
        span = float(np.ptp(np.percentile(a, [1, 99])))
        if score < 3 or span < 0.16 or light.std() < 0.018:
            raise ValueError(
                f"Clock contrast {score:.2f} or tonal range {span:.2f} too low"
            )
        thumb = np.asarray(image.convert("L").resize((17, 16)))
        dhash = np.packbits(thumb[:, 1:] > thumb[:, :-1]).tobytes().hex()
        return {
            "contrast": round(score, 2),
            "span": round(span, 2),
            "fingerprint": dhash,
        }


def load(batch):
    return json.loads((batch / "manifest.json").read_text())


def valid(batch):
    m = load(batch)
    if m["id"] != batch.name or not re.fullmatch("[a-z0-9-]+", batch.name):
        raise ValueError("Invalid ID")
    path = batch / "original.webp"
    if (
        path.is_symlink()
        or digest(path) != m["sha256"]
        or check(path, DEVICES[m["device"]], m["dark_clock"]) != m["quality"]
    ):
        raise ValueError("Asset changed")
    return m


@contextmanager
def locked(name="queue", *, wait=True):
    STORE.mkdir(parents=True, exist_ok=True)
    with (STORE / f"{name}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield


def can_publish(batch):
    """Legacy CLI approvals are for PRs only, never an automatic merge."""
    marker = batch / "approved.json"
    return (
        not (batch / "rejected.json").exists()
        and marker.is_file()
        and json.loads(marker.read_text())
        == {"manifest": digest(batch / "manifest.json"), "action": "publish"}
    )


def approved(batch):
    marker = batch / "approved.json"
    return can_publish(batch) or (
        not (batch / "rejected.json").exists()
        and marker.is_file()
        and json.loads(marker.read_text())
        == {"manifest": digest(batch / "manifest.json")}
    )


def status(batch):
    if (batch / "live.json").exists():
        return "live"
    if (batch / "pr.json").exists():
        return "submitted"
    if (batch / "rejected.json").exists():
        return "rejected"
    return "approved" if approved(batch) else "pending"


def decide(batch, action, token):
    """Under queue lock, bind a single decision to the exact previewed manifest."""
    if action not in {"publish", "reject", "propose"} or status(batch) != "pending":
        raise ValueError("Not pending or unknown action")
    valid(batch)
    if digest(batch / "manifest.json") != token:
        raise ValueError("Review has changed. Reload before approving")
    record = {"manifest": token}
    if action == "publish":
        record["action"] = action
    write(batch / ("rejected.json" if action == "reject" else "approved.json"), record)


def batches():
    return sorted(p.parent for p in QUEUE.glob("wp-*/manifest.json"))


def create(recipe, device, seed):
    key = f"wp-{seed}-{recipe}"
    batch = QUEUE / key
    if batch.exists():
        if valid(batch)["device"] != device:
            raise ValueError("ID already used")
        return batch
    dims = DEVICES[device]
    series, style, en, zh, alt, description, tags, terms, dark = RECIPES[recipe]
    with TemporaryDirectory(dir=STORE) as temp:
        stage = Path(temp) / key
        stage.mkdir()
        pic = render(recipe, seed, (dims["width"], dims["height"]))
        path = stage / "original.webp"
        pic.save(path, quality=94, method=5)
        quality = check(path, dims, dark)
        for prev in batches():
            other = load(prev)
            distance = (
                int(other["quality"]["fingerprint"], 16)
                ^ int(quality["fingerprint"], 16)
            ).bit_count()
            if digest(path) == other["sha256"] or distance <= 10:
                raise ValueError(
                    f"Near duplicate of {prev.name}, choose another composition"
                )
        m = {
            "id": key,
            "recipe": recipe,
            "seed": seed,
            "device": device,
            "quality": quality,
            "sha256": digest(path),
            "series": series,
            "style": style,
            "title": en,
            "alt": alt,
            "dark_clock": dark,
            "tags": tags.split(),
            "zh": {"title": zh, "alt": description, "searchTerms": terms.split()},
        }
        write(stage / "manifest.json", m)
        stage.rename(batch)
    return batch


def review_page():
    sections = []
    for b in reversed(batches()):
        m = load(b)
        d = DEVICES[m["device"]]
        label = {
            "pending": "待审核",
            "approved": "已批准",
            "submitted": "已提交",
            "live": "已上线",
            "rejected": "未通过",
        }[status(b)]
        path = f"candidates/{b.name}/original.webp"
        sections.append(f"""<article><a href="{path}"><img src="{path}" alt="{escape(m["zh"]["alt"])}"><strong style="color:{"#122039" if m["dark_clock"] else "white"}">09:41</strong></a>
        <h2>{escape(m["zh"]["title"])} <small>{label}</small></h2>
        <p>{escape(d["name"])} · {d["width"]} × {d["height"]} · 时钟对比度 {m["quality"]["contrast"]}∶1</p>
        <code>{escape(b.name)}</code></article>""")
    (STORE / "review.html").write_text(
        """<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Unfold Paper · 本地审片</title>
<style>body{margin:4vw auto;max-width:1250px;padding:0 4vw;font:15px/1.5 system-ui;background:#f6f8fe;color:#132347}header,h2{display:flex;align-items:center;justify-content:space-between}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,425px),1fr));gap:34px 24px}a,img{display:block;width:100%;border-radius:14px}a{position:relative;overflow:hidden;container-type:inline-size}strong{display:none;position:absolute;top:7%;left:0;width:100%;text-align:center;font:600 11cqw/1.3 system-ui}body:has(:checked) strong{display:block}body:has(:checked) a:after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent 48%,#0003 50%,#fff2 51%,transparent 52%)}small{font-size:13px;color:#174ddd}p,code{color:#526487;margin:4px 0}h2{margin:12px 0 4px}label{white-space:nowrap}h1{font-size:clamp(18px,3vw,32px)}</style>
<header><h1>Unfold Paper · 本地审片</h1><label><input type=checkbox> 时钟与折痕</label></header><p>点击查看原图。检查细节、画面重心、折痕和时钟，按编号反馈。</p><br><main>"""
        + "".join(sections)
        + "</main></html>",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    draw = sub.add_parser("draw")
    draw.add_argument("recipe", choices=RECIPES)
    draw.add_argument("device", choices=DEVICES)
    draw.add_argument("seed", type=int)
    for verb in ["daily", "review"]:
        sub.add_parser(verb)
    sub.add_parser("approve").add_argument("id")
    args = parser.parse_args()
    QUEUE.mkdir(parents=True, exist_ok=True)
    with (STORE / "queue.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action == "daily":
            day = datetime.now(TZ).date()
            if len([b for b in batches() if status(b) == "pending"]) >= 12:
                print("Review queue full")
                return
            print(
                create(
                    list(RECIPES)[day.toordinal() % len(RECIPES)],
                    list(DEVICES)[day.toordinal() % len(DEVICES)],
                    int(day.strftime("%Y%m%d")),
                )
            )
        if args.action == "draw":
            if args.seed < 0:
                parser.error("Seed must be nonnegative")
            print(create(args.recipe, args.device, args.seed))
        if args.action == "approve":
            batch = QUEUE / args.id
            if batch not in batches():
                parser.error("Unknown candidate")
            decide(batch, "propose", digest(batch / "manifest.json"))
        review_page()
        print(STORE / "review.html")


if __name__ == "__main__":
    main()
