"""One recoverable local batch a day. No credentials, agent or cloud inference."""

import argparse
import json
import shutil
import time
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import briefs
import comfy
import numpy as np
import queue_art as q
from PIL import Image, ImageOps


class Rejected(ValueError):
    """A candidate quality issue, distinct from a broken pipeline."""


def features(image):
    """Fixed, inspectable descriptors. No rendering, embeddings or model weights."""
    a = np.asarray(image.convert("RGB").resize((144, 96)), dtype=float) / 255
    y = a @ [0.2126, 0.7152, 0.0722]
    edges = np.hypot(*np.gradient(y))
    # Coarse mass distribution, colour palette and detail at the top and seam.
    return np.round(
        np.r_[
            y.reshape(3, 32, 3, 48).mean((1, 3)).ravel(),
            np.percentile(a, [10, 50, 90], axis=(0, 1)).ravel(),
            np.mean(np.ptp(a, axis=-1)),
            y.std(),
            4 * edges.mean(),
            4 * edges[:29].mean(),
            4 * edges[:, 65:79].mean(),
        ],
        5,
    ).tolist()


def preferences():
    path = q.STORE / "preferences.json"
    memory = json.loads(path.read_text()) if path.is_file() else []
    for b in q.batches():
        verdict = q.status(b)
        if verdict == "pending":
            continue
        m = q.load(b)
        if m.get("features") and (verdict == "rejected" or q.approved(b)):
            memory.append(
                {
                    "features": m["features"],
                    "rating": -1 if verdict == "rejected" else 1,
                }
            )
    return memory


def preference(features, memory):
    # One closest example per verdict avoids 25 positive votes drowning out 2 negatives.
    if not memory:
        return 0.0
    d = {}
    for r in memory:
        diff = np.asarray(features) - np.asarray(r["features"])
        dist = float(np.sqrt(np.mean(diff**2)))
        d[r["rating"]] = min(d.get(r["rating"], 1.0), dist)
    weights = {k: 1 / (0.025 + v) ** 2 for k, v in d.items()}
    return sum(k * v for k, v in weights.items()) / sum(weights.values())


def prepare(folder, source, m, device, memory):
    dims = q.DEVICES[device]
    size = (dims["width"], dims["height"])
    path = folder / "original.webp"
    with Image.open(source) as img:
        if (
            img.size != (1792, 1264)
            or img.format != "PNG"
            or getattr(img, "n_frames", 1) != 1
        ):
            raise Rejected("Unexpected source dimensions or format")
        screen = ImageOps.fit(img.convert("RGB"), size, method=Image.Resampling.LANCZOS)
        screen.info.clear()
        screen.save(path, quality=95, method=5)
    # Pick the higher-contrast clock. A failing light version need not reject dark text.
    options = []
    for dark in (True, False):
        try:
            options.append((q.check(path, dims, dark), dark))
        except ValueError as exc:
            failure = str(exc)
    if not options:
        raise Rejected(failure)
    quality, dark = max(options, key=lambda v: v[0]["contrast"])
    f = features(screen)
    score = preference(f, memory)
    # Quiet hinge and sky modestly influence order, never decide approval.
    rank = score - 0.5 * (f[-2] + f[-1]) + min(quality["contrast"], 10) / 100
    m = {k: v for k, v in m.items() if k != "prompt"}
    m.update(
        device=device,
        quality=quality,
        dark_clock=dark,
        sha256=q.digest(path),
        source_size=[1792, 1264],
        source_sha256=q.digest(source),
        generator="comfyui",
        features=f,
        preference=round(score, 4),
        rank=round(rank, 4),
    )
    q.write(folder / "manifest.json", m)
    return m


def duplicate(m, others):
    for other in others:
        diff = int(other["quality"]["fingerprint"], 16) ^ int(
            m["quality"]["fingerprint"], 16
        )
        if m["sha256"] == other["sha256"] or diff.bit_count() <= 10:
            return other["id"]


def produce(day):
    with q.locked("production", wait=False):
        return batch(day)


def batch(day):
    name = day.isoformat()
    receipt = q.STORE / f"batch-{name}.json"
    if receipt.exists():
        return json.loads(receipt.read_text())
    q.QUEUE.mkdir(parents=True, exist_ok=True)
    with q.locked():
        if sum(q.status(b) == "pending" for b in q.batches()) >= 12:
            return {"skipped": "12 pending reviews"}
        memory = preferences()
    entries = []
    deadline = time.monotonic() + 3180
    for i in range(4):
        m = briefs.plan(day, i)
        key = m["id"]
        folder = q.STORE / "sources" / key
        entry = {"id": key}
        if i and time.monotonic() > deadline - 600:
            entry["skipped"] = "generation time budget"
            entries.append(entry)
            continue
        try:
            src = comfy.generate(folder, comfy.workflow(key, m, m["seed"]), deadline)
        except TimeoutError:
            if not any("rank" in r for r in entries):
                raise
            entry["deferred"] = "check saved job before resuming"
            entries.append(entry)
            break
        device = list(q.DEVICES)[(day.toordinal() + i) % len(q.DEVICES)]
        try:
            result = prepare(folder, src, m, device, memory)
            entry["rank"] = result["rank"]
        except Rejected as exc:
            entry["rejected"] = str(exc)
        entries.append(entry)
    chosen = []
    with q.locked():
        existing = [q.load(b) for b in q.batches()]
        remaining = 12 - sum(q.status(b) == "pending" for b in q.batches())
        for row in sorted(
            (e for e in entries if "rank" in e), key=lambda e: -e["rank"]
        ):
            key = row["id"]
            source = q.STORE / "sources" / key
            dest = q.QUEUE / key
            if dest.exists():
                if q.valid(dest)["sha256"] != q.load(source)["sha256"]:
                    raise ValueError("ID already used")
                chosen.append(key)
                continue
            m = q.load(source)
            similar = duplicate(m, existing)
            if similar:
                row["rejected"] = "similar to " + similar
                continue
            if len(chosen) >= 2 or not remaining:
                row["reserve"] = True
                continue
            with TemporaryDirectory(dir=q.STORE) as tmp:
                stage = Path(tmp) / key
                stage.mkdir()
                for fn in ("original.webp", "manifest.json"):
                    shutil.copyfile(source / fn, stage / fn)
                q.valid(stage)
                stage.rename(dest)
            existing.append(m)
            chosen.append(key)
            remaining -= 1
        report = {
            "date": name,
            "entries": entries,
            "shortlist": chosen,
            "reference_count": len(memory),
        }
        q.review_page()
        q.write(receipt, report)
        return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--day", type=date.fromisoformat, default=datetime.now(q.TZ).date())
    args = p.parse_args()
    print(json.dumps(produce(args.day), ensure_ascii=False, indent=2))
