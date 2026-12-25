#!/usr/bin/env bash
# Optional, run after publishing originals. Regular HTML builds stay offline.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p public/previews
PYTHONPATH=scripts python3 -B - > "$work/sources" <<'PY'
from build_pages import PUBLIC, build_items, preview_stem, read
from urllib.parse import urlsplit

rows = read(PUBLIC / "data/wallpapers.json")["items"]
for item in build_items(rows, {}, {}, False):
    url = item["img"]["full"]
    if urlsplit(url).netloc == "img.unfoldpaper.com" and item["w"] >= 1280:
        print(preview_stem(item["id"], url), url, sep="\t")
PY

while IFS=$'\t' read -r stem url; do
    base="public/previews/$stem"
    if [[ -s "$base-240.webp" && -s "$base-480.webp" && -s "$base-800.webp" && -s "$base-1280.webp" ]]; then continue; fi
    if [[ -n "${1:-}" ]]; then
        src="$1/$stem.webp"
    else
        src="$work/original"
        curl --fail --silent --show-error --retry 2 --max-time 120 "$url" -o "$src"
    fi
    for width in 240 480 800 1280; do
        if [[ -s "$base-$width.webp" ]]; then continue; fi
        quality=82
        if [[ "$width" == 240 ]]; then quality=74; fi
        cwebp -quiet -resize "$width" 0 -blend_alpha 0xe4ecff -m 5 -q "$quality" \
            "$src" -o "$work/$width.webp"
        mv "$work/$width.webp" "$base-$width.webp"
    done
done < "$work/sources"
