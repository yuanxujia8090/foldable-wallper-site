"""Generate the four Christmas trials using the existing local review pipeline."""

import shutil
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import comfy
import daily
import queue_art as q

TRIALS = (
    ("pine", "Snow Pines", "雪松夜", "A minimal ink landscape with snow-covered evergreen pines clustered at the lower left, slate blue dusk, nearly blank sky, fine paper grain."),
    ("window", "Winter Window", "雪夜暖窗", "An editorial architectural illustration of a single amber window in a snowbound dark spruce cabin, low on the right, large quiet midnight-blue sky."),
    ("glass", "Frosted Ornament", "雾玻璃挂饰", "A macro still life of a single frosted jade glass Christmas bauble, tiny reflected silver highlights, deep teal negative space and calm edges."),
    ("branches", "Winter Papercut", "冬枝剪影", "A tactile Swiss-modern papercut using cream, muted forest green and a few burgundy berries, evergreen branches along the bottom and outer edges."),
)


def main():
    assert len({row[0] for row in TRIALS}) == len(TRIALS) == 4
    with q.locked("production", wait=False):
        deadline = time.monotonic() + 3180
        memory = daily.preferences()
        for index, (slug, en, zh, prompt) in enumerate(TRIALS):
            seed = 2026123180 + index
            key = f"wp-{seed}-christmas-{slug}"
            folder = q.STORE / "sources" / key
            dest = q.QUEUE / key
            if dest.exists():
                q.valid(dest)
                print(key, "already queued", flush=True)
                continue
            brief = dict(
                id=key, seed=seed, recipe=f"christmas-{slug}", style="minimal",
                series=None, title=en, alt=prompt, tags=["christmas", "winter"],
                zh=dict(title=zh, alt=f"低饱和冬季壁纸《{zh}》。", searchTerms=["圣诞", "冬季", zh]),
                prompt=prompt,
            )
            print(key, "generating", flush=True)
            source = comfy.generate(folder, comfy.workflow(key, brief, seed), deadline)
            try:
                made = daily.prepare(folder, source, brief, list(q.DEVICES)[index % len(q.DEVICES)], memory)
            except daily.Rejected as exc:
                print(key, "quality check failed:", exc, flush=True)
                continue
            with q.locked():
                similar = daily.duplicate(made, [q.load(batch) for batch in q.batches()])
                if similar:
                    print(key, "similar to", similar, flush=True)
                    continue
                if sum(q.status(batch) == "pending" for batch in q.batches()) >= 12:
                    print(key, "saved locally; review queue is full", flush=True)
                    continue
                with TemporaryDirectory(dir=q.STORE) as tmp:
                    stage = Path(tmp) / key
                    stage.mkdir()
                    for name in ("original.webp", "manifest.json"):
                        shutil.copyfile(folder / name, stage / name)
                    q.valid(stage)
                    stage.rename(dest)
            print(key, "pending", flush=True)


if __name__ == "__main__":
    main()
