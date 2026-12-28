"""Single-image, local-only ComfyUI transport. Caller serializes generations."""

import json
import re
import subprocess
import time
from urllib import parse, request
from urllib.error import URLError

import queue_art as q

ENDPOINT = "http://127.0.0.1:8000"


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect from ComfyUI")


def call(path, payload=None, *, binary=False, timeout=25):
    body = json.dumps(payload).encode() if payload is not None else None
    req = request.Request(ENDPOINT + path, body, {"Content-Type": "application/json"})
    opener = request.build_opener(request.ProxyHandler({}), NoRedirect())
    limit = 64 * 1024 * 1024
    with opener.open(req, timeout=timeout) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("ComfyUI response too large")
    return raw if binary else json.loads(raw)


def ready(deadline):
    launched = False
    while time.monotonic() < deadline:
        try:
            queue = call("/queue", timeout=4)
            if queue["queue_running"] == [] and queue["queue_pending"] == []:
                return
        except (URLError, TimeoutError):
            if not launched:
                subprocess.run(
                    ["open", "-g", "-a", "Comfy Desktop"], check=True, timeout=20
                )
                launched = True
        time.sleep(8)
    raise TimeoutError("Local ComfyUI is offline or busy")


def workflow(key, recipe, seed):
    def node(kind, **inputs):
        return {"class_type": kind, "inputs": inputs}

    prompt = (
        recipe["prompt"]
        + " Horizontal full bleed artwork. The top third is a single calm tone. Keep the middle vertical strip free of small objects. Unbroken composition, subtle detail at full size. No writing, no stamp, no logos, no mockup or frame."
    )
    return {
        "1": node(
            "UNETLoader",
            unet_name="qwen_image_2.1_int8_convrot.safetensors",
            weight_dtype="default",
        ),
        "2": node(
            "CLIPLoader",
            clip_name="qwen3vl_8b_int8_convrot.safetensors",
            type="qwen_image",
            device="default",
        ),
        "3": node("VAELoader", vae_name="qwen_image_2.1_vae_bf16.safetensors"),
        "4": node(
            "TextEncodeQwenImage21",
            clip=["2", 0],
            prompt=prompt,
            negative_prompt="text, logo, watermark, signature, lettering, people, figures, phone, poster border, symbols, captions, collage, split screen, halo, oversharpened",
            resolution=1024,
        ),
        "6": node("EmptyLatentImage", width=1792, height=1264, batch_size=1),
        "7": node(
            "KSampler",
            model=["1", 0],
            positive=["4", 0],
            negative=["4", 1],
            latent_image=["6", 0],
            seed=seed,
            steps=25,
            cfg=1.0,
            sampler_name="euler",
            scheduler="simple",
            denoise=1.0,
        ),
        "8": node("VAEDecode", samples=["7", 0], vae=["3", 0]),
        "9": node("SaveImage", images=["8", 0], filename_prefix="UnfoldPaper/" + key),
    }


def generate(folder, graph, deadline):
    folder.mkdir(parents=True, exist_ok=True)
    receipt = folder / "job.json"
    output = folder / "source.png"
    if not receipt.exists():
        ready(min(deadline, time.monotonic() + 300))
        job = {"graph": graph, "state": "uncertain"}
        q.write(receipt, job)
        reply = call("/prompt", {"prompt": graph})
        if reply.get("node_errors") or not re.fullmatch(
            "[a-zA-Z0-9_-]+", reply.get("prompt_id", "")
        ):
            raise ValueError("No valid receipt. Inspect ComfyUI before retrying")
        job.update(state="submitted", prompt_id=reply["prompt_id"])
        q.write(receipt, job)
    job = json.loads(receipt.read_text())
    if job["graph"] != graph:
        raise ValueError("Different workflow already exists for this candidate")
    if job["state"] == "complete":
        if output.is_symlink() or q.digest(output) != job["sha256"]:
            raise ValueError("Source changed")
        return output
    if job["state"] != "submitted":
        raise ValueError("Uncertain or failed job. Inspect receipt before retrying")
    ident = job["prompt_id"]
    while time.monotonic() < deadline:
        entry = call("/history/" + ident).get(ident)
        if not entry:
            time.sleep(6)
            continue
        if entry["prompt"][1:3] != [ident, graph]:
            raise ValueError("ComfyUI returned another graph")
        status = entry["status"]
        if status["status_str"] != "success" or not status["completed"]:
            job.update(state="failed")
            q.write(receipt, job)
            raise ValueError("Generation failed")
        (image,) = entry["outputs"]["9"]["images"]
        if (
            image["type"] != "output"
            or image["subfolder"] != "UnfoldPaper"
            or not re.fullmatch(r"[\w-]+\.png", image["filename"])
        ):
            raise ValueError("Unexpected output path")
        params = {k: image[k] for k in ("filename", "subfolder", "type")}
        raw = call("/view?" + parse.urlencode(params), binary=True)
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid ComfyUI output")
        temp = output.with_suffix(".tmp")
        temp.write_bytes(raw)
        temp.replace(output)
        job.update(state="complete", sha256=q.digest(output))
        q.write(receipt, job)
        return output
    raise TimeoutError("Receipt saved, resume without submitting again")
