#!/usr/bin/env python3
"""Read-only Unfold Paper inventory. Never submit, collect, approve or publish."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def probe(endpoint, path):
    if endpoint not in ("http://127.0.0.1:8000", "http://127.0.0.1:8188"):
        raise ValueError("Only local ComfyUI endpoints are supported")
    with urlopen(endpoint + path, timeout=4) as response:
        return json.load(response)


def receipt_state(record):
    pid = (record.get("receipt") or {}).get("prompt_id")
    if not isinstance(pid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", pid):
        return "missing_receipt"
    endpoint = record["endpoint"]
    try:
        queue = probe(endpoint, "/queue")
        for key in ("queue_running", "queue_pending"):
            if any(row[1] == pid for row in queue[key]):
                return key
        history = probe(endpoint, "/history/" + pid)
    except (OSError, ValueError):
        return "probe_failed"
    if pid not in history:
        return "absent_from_queue_and_history"
    return history[pid].get("status", {}).get("status_str", "unknown")


def inventory(skill, check_comfy=False):
    cfg = read(skill / "config.json")
    root = Path(cfg["materials_parent"]) / cfg["campaign"]
    deck = read(skill / "deck/iphone-duo-20.json")["cards"]
    ledger = root / "ledger.json"
    if not ledger.exists() and root.exists() and any(root.iterdir()):
        raise ValueError("Nonempty campaign has no ledger")
    entries = read(ledger)["cards"] if ledger.exists() else {
        card["id"]: {"status": "unused"} for card in deck
    }
    if set(entries) != {card["id"] for card in deck}:
        raise ValueError("Deck and ledger IDs differ")
    approval = root / "review-approved.json"
    allowed = read(approval)["ids"] if approval.exists() else []
    if not isinstance(allowed, list) or not all(isinstance(i, str) for i in allowed):
        raise ValueError("Expected review-approved.json with a list of string IDs")
    catalog = read(Path(cfg["site_repo"]) / "public/data/wallpapers.json")["items"]
    known = {row["id"].casefold() for row in catalog}
    report = {
        "campaign": cfg["campaign"],
        "catalog_published": sum(i.get("status", "published") == "published" for i in catalog),
        "counts": Counter(entry["status"] for entry in entries.values()),
        "in_progress": [],
        "packaged": [],
        "approved_new_ids": [],
    }
    for card in deck:
        key = card["id"]
        entry = entries[key]
        if entry["status"] == "unused":
            continue
        batch = Path(entry["batch"]).resolve()
        if batch.parent != root.resolve():
            raise ValueError(f"{key}: batch outside campaign")
        record = read(batch / "generation.json")
        if entry["status"] != "packaged":
            row = {"id": key, "generation": record["status"]}
            if check_comfy and record["status"] in ("submitted", "submission_unknown"):
                row["receipt"] = receipt_state(record)
            report["in_progress"].append(row)
            continue
        if read(batch / "content.json")["site_id"] != key:
            raise ValueError(f"{key}: content ID mismatch")
        review = read(batch / "manifest.json")["visual_review"]
        exists = key.casefold() in known
        report["packaged"].append({
            "id": key, "review": review, "listed": key in allowed, "in_catalog": exists
        })
        if review == "approved" and key in allowed and not exists:
            report["approved_new_ids"].append(key)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", type=Path, default=Path.home() / ".hermes/skills/unfoldpaper-daily")
    parser.add_argument("--check-comfy", action="store_true", help="GET local queue and history for open receipts")
    args = parser.parse_args()
    try:
        print(json.dumps(inventory(args.skill, args.check_comfy), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        sys.exit(f"Inventory failed: {exc}")
